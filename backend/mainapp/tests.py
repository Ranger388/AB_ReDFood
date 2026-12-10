import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from mainapp.models import (
    Allergen,
    HealthConstraint,
    Ingredient,
    IngredientAllergen,
    Interaction,
    Recipe,
    RecipeIngredient,
    RecipeNutrition,
    RecommendationSession,
    Restaurant,
    RestaurantState,
    RestaurantVisitRecord,
)
from mainapp.providers import (
    AmapMapProvider,
    GeoPoint,
    MockEmbeddingProvider,
    ProviderTimeout,
    ProviderUnavailable,
)
from mainapp.services.auth import issue_tokens
from mainapp.services.feedback_signals import feedback_signals
from mainapp.services.profile import ensure_profile
from mainapp.services.ranking import rank_restaurants


@override_settings(
    PROVIDER_MODE="mock",
    LLM_PROVIDER="mock",
    EMBEDDING_PROVIDER="mock",
    MAP_PROVIDER="mock",
    CONTENT_PROVIDER="mock",
)
class ApiBaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="tester",
            password="demo-password-123",
        )
        cls.profile = ensure_profile(cls.user)
        cls.profile.cuisines = ["川菜", "家常菜"]
        cls.profile.budget_per_person = Decimal("80")
        cls.profile.spice_level = "mild"
        cls.profile.save()

        cls.peanut = Allergen.objects.create(code="peanut", name="花生")
        cls.peanut_ingredient = Ingredient.objects.create(
            name="花生米",
            aliases=["花生"],
        )
        IngredientAllergen.objects.create(
            ingredient=cls.peanut_ingredient,
            allergen=cls.peanut,
        )
        cls.tofu = Ingredient.objects.create(name="嫩豆腐")
        cls.chicken = Ingredient.objects.create(name="鸡胸肉")
        cls.tomato = Ingredient.objects.create(name="番茄")

        cls.safe_recipe = cls._recipe(
            "少油麻婆豆腐",
            [cls.tofu, cls.chicken],
            cuisine="川菜",
            tags=["川菜", "微辣", "低脂"],
            fat=8,
            protein=24,
        )
        cls.peanut_recipe = cls._recipe(
            "宫保鸡丁",
            [cls.chicken, cls.peanut_ingredient],
            cuisine="川菜",
            tags=["川菜", "微辣", "坚果"],
            fat=18,
            protein=25,
        )
        cls.tomato_recipe = cls._recipe(
            "番茄豆腐煲",
            [cls.tomato, cls.tofu],
            cuisine="家常菜",
            tags=["家常菜", "清淡"],
            fat=6,
            protein=12,
        )

        now = datetime(2026, 12, 8, 9, 30, tzinfo=UTC)
        cls.restaurant_a = Restaurant.objects.create(
            amap_poi_id="B0DEMO0001",
            name="巷里川小馆",
            category="川菜",
            address="杭州市滨江区示例路 1 号",
            city="杭州",
            lat=30.2101,
            lng=120.2188,
            phone="0571-88000001",
            rating=4.7,
            avg_cost=Decimal("76"),
            business_status="open",
            business_hours=[
                {"days": "mon-sun", "open": "11:00", "close": "22:00"}
            ],
            tags=["川菜", "四人桌", "微辣可调"],
            last_synced_at=now,
            is_demo=True,
        )
        cls.restaurant_b = Restaurant.objects.create(
            amap_poi_id="B0DEMO0002",
            name="江南小灶",
            category="家常菜",
            address="杭州市滨江区示例路 2 号",
            city="杭州",
            lat=30.2061,
            lng=120.2120,
            phone="0571-88000002",
            rating=4.5,
            avg_cost=Decimal("88"),
            business_status="open",
            business_hours=[
                {"days": "mon-sun", "open": "10:30", "close": "21:30"}
            ],
            tags=["家常菜", "包间", "不辣可选"],
            last_synced_at=now,
            is_demo=True,
        )
        cls.restaurant_c = Restaurant.objects.create(
            amap_poi_id="B0DEMO0003",
            name="榕下食集",
            category="融合菜",
            address="杭州市滨江区示例路 3 号",
            city="杭州",
            lat=30.2141,
            lng=120.2250,
            phone="0571-88000003",
            rating=4.6,
            avg_cost=Decimal("72"),
            business_status="unknown",
            business_hours=[],
            tags=["融合菜", "四人桌", "环境安静"],
            last_synced_at=now,
            is_demo=True,
        )
        cls.token = issue_tokens(cls.user)["access_token"]

    @classmethod
    def _recipe(cls, title, ingredients, *, cuisine, tags, fat, protein):
        embedder = MockEmbeddingProvider()
        recipe = Recipe.objects.create(
            title=title,
            summary=f"{title}的家常做法",
            cuisine=cuisine,
            difficulty="easy",
            cook_time_min=25,
            servings=2,
            steps=[
                {"order": 1, "text": "准备食材", "duration_min": 5},
                {"order": 2, "text": "加热烹饪", "duration_min": 15},
            ],
            tags=tags,
            embedding=embedder.embed([title])[0],
            quality_score=0.9,
            is_demo=True,
        )
        for index, ingredient in enumerate(ingredients):
            RecipeIngredient.objects.create(
                recipe=recipe,
                ingredient=ingredient,
                amount=Decimal(str(100 + index * 20)),
                unit="g",
            )
        RecipeNutrition.objects.create(
            recipe=recipe,
            kcal=280,
            protein_g=protein,
            fat_g=fat,
            carb_g=18,
            fiber_g=4,
            sugar_g=3,
            sodium_mg=600,
            purine_mg=80,
        )
        return recipe

    def auth_headers(self):
        return {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}

    def post_json(self, path, payload, **extra):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            **self.auth_headers(),
            **extra,
        )


class HealthAndAuthTests(ApiBaseTest):
    def test_healthz_is_public(self):
        response = self.client.get("/api/v1/healthz")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["providers"]["llm"]["mode"], "mock")

    def test_demo_header_creates_profile(self):
        response = self.client.get(
            "/api/v1/profile",
            HTTP_X_DEMO_USER="访客一",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["city"], "杭州")
        self.assertIsInstance(data["cuisines"], list)

    def test_jwt_profile(self):
        response = self.client.get("/api/v1/profile", **self.auth_headers())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["budget_per_person"], 80.0)

    def test_register_login_and_refresh(self):
        register = self.client.post(
            "/api/v1/auth/register",
            data=json.dumps(
                {
                    "username": "lin",
                    "email": "lin@example.com",
                    "password": "demo-password-123",
                    "nickname": "林",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(register.status_code, 201)
        self.assertIn("access_token", register.json())

        login = self.client.post(
            "/api/v1/auth/login",
            data=json.dumps(
                {
                    "username": "lin",
                    "password": "demo-password-123",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(login.status_code, 200)
        refresh = self.client.post(
            "/api/v1/auth/refresh",
            data=json.dumps({"refresh_token": login.json()["refresh_token"]}),
            content_type="application/json",
        )
        self.assertEqual(refresh.status_code, 200)
        self.assertIn("access_token", refresh.json())

    def test_unauthenticated_profile_is_rejected(self):
        response = self.client.get("/api/v1/profile")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "AUTH_REQUIRED")


class ProfileConstraintTests(ApiBaseTest):
    def test_constraint_crud_and_conflict(self):
        created = self.post_json(
            "/api/v1/profile/constraints",
            {
                "code": "low_fat",
                "name": "低脂目标",
                "type": "goal",
                "severity": "goal",
                "active": True,
                "note": "晚餐优先低脂",
            },
        )
        self.assertEqual(created.status_code, 201)
        constraint_id = created.json()["id"]

        duplicate = self.post_json(
            "/api/v1/profile/constraints",
            {
                "code": "low_fat",
                "name": "重复目标",
                "type": "goal",
                "severity": "goal",
            },
        )
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json()["code"], "CONFLICT")

        patched = self.client.patch(
            f"/api/v1/profile/constraints/{constraint_id}",
            data=json.dumps({"active": False}),
            content_type="application/json",
            **self.auth_headers(),
        )
        self.assertEqual(patched.status_code, 200)
        self.assertFalse(patched.json()["active"])

        deleted = self.client.delete(
            f"/api/v1/profile/constraints/{constraint_id}",
            **self.auth_headers(),
        )
        self.assertEqual(deleted.status_code, 204)


class RecommendationTests(ApiBaseTest):
    def test_recipe_recommendation(self):
        response = self.post_json(
            "/api/v1/recommend",
            {
                "query": "今晚在家做个低脂川菜，两个人吃",
                "options": {"max_recipes": 3, "max_restaurants": 0},
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "recipe")
        self.assertGreaterEqual(len(data["recipes"]), 1)
        self.assertEqual(data["restaurants"], [])
        self.assertIn("score_breakdown", data["recipes"][0])
        self.assertIn("timings", data)
        self.assertIn("trace", data)
        self.assertIn("map_state", data)
        for key in (
            "total_ms",
            "intent_ms",
            "profile_ms",
            "recipe_ms",
            "restaurant_ms",
            "geo_ms",
            "ranking_ms",
            "explain_ms",
        ):
            self.assertIn(key, data["timings"])

    def test_peanut_constraint_filters_before_ranking(self):
        HealthConstraint.objects.create(
            user=self.user,
            code="peanut_allergy",
            name="花生过敏",
            type="allergy",
            severity="hard",
            active=True,
        )
        response = self.post_json(
            "/api/v1/recommend",
            {
                "query": "在家做川菜",
                "options": {"max_recipes": 5, "max_restaurants": 0},
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("peanut_allergy", data["constraints_applied"])
        self.assertNotIn(
            str(self.peanut_recipe.pk),
            [item["id"].split("-")[-1] for item in data["recipes"]],
        )
        self.assertIn(
            "peanut_allergy",
            data["recipes"][0]["constraint_check"]["hard_constraints_applied"],
        )

    def test_restaurant_recommendation(self):
        response = self.post_json(
            "/api/v1/recommend",
            {
                "query": "附近人均 80 左右，适合四个人聚餐，不要太辣",
                "options": {"max_recipes": 0, "max_restaurants": 3},
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "restaurant")
        self.assertEqual(data["recipes"], [])
        self.assertGreaterEqual(len(data["restaurants"]), 1)
        self.assertTrue(data["restaurants"][0]["address"])

    def test_both_recommendation(self):
        response = self.post_json(
            "/api/v1/recommend",
            {
                "query": "今晚要么在家做，要么附近吃，帮我决定",
                "options": {"max_recipes": 2, "max_restaurants": 2},
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "both")
        self.assertGreaterEqual(len(data["recipes"]), 1)
        self.assertGreaterEqual(len(data["restaurants"]), 1)

    def test_provider_failure_returns_degraded_result(self):
        with patch(
            "mainapp.services.retrieval.get_map_provider",
            side_effect=ProviderTimeout("地图超时", provider="map"),
        ):
            response = self.post_json(
                "/api/v1/recommend",
                {
                    "query": "附近川菜",
                    "options": {"max_recipes": 0, "max_restaurants": 3},
                },
            )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["degraded"])
        self.assertGreaterEqual(len(data["restaurants"]), 1)
        self.assertEqual(data["map_state"]["reason"], "provider_timeout")

    def test_sse_event_order(self):
        response = self.client.post(
            "/api/v1/chat/stream",
            data=json.dumps(
                {
                    "query": "今晚要么在家做，要么附近吃，帮我决定",
                    "options": {"max_recipes": 1, "max_restaurants": 1},
                }
            ),
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 200)
        body = b"".join(response.streaming_content).decode("utf-8")
        events = [
            line.removeprefix("event: ")
            for line in body.splitlines()
            if line.startswith("event: ")
        ]
        self.assertEqual(events[0], "session")
        self.assertEqual(events[-1], "done")
        self.assertIn("intent", events)
        self.assertIn("result", events)
        self.assertGreater(events.count("agent_status"), 0)
        positions = [
            events.index("session"),
            events.index("agent_status"),
            events.index("intent"),
            events.index("token"),
            events.index("result"),
            events.index("done"),
        ]
        self.assertEqual(positions, sorted(positions))

    def test_history_detail_keeps_snapshot(self):
        response = self.post_json(
            "/api/v1/recommend",
            {
                "query": "在家做个低脂川菜",
                "options": {"max_recipes": 2, "max_restaurants": 0},
            },
        )
        session_id = response.json()["session_id"]
        before = self.client.get(
            f"/api/v1/sessions/{session_id}",
            **self.auth_headers(),
        ).json()["result"]

        patch_response = self.client.patch(
            "/api/v1/profile",
            data=json.dumps({"budget_per_person": 150, "cuisines": ["粤菜"]}),
            content_type="application/json",
            **self.auth_headers(),
        )
        self.assertEqual(patch_response.status_code, 200)

        after = self.client.get(
            f"/api/v1/sessions/{session_id}",
            **self.auth_headers(),
        ).json()["result"]
        self.assertEqual(before, after)

    def test_feedback_is_idempotent_and_toggles_state(self):
        response = self.post_json(
            "/api/v1/recommend",
            {
                "query": "附近川菜",
                "options": {"max_recipes": 0, "max_restaurants": 1},
            },
        )
        data = response.json()
        item_id = data["restaurants"][0]["id"]
        session_id = data["session_id"]
        payload = {
            "idempotency_key": "fb-test-1",
            "session_id": session_id,
            "item_type": "restaurant",
            "item_id": item_id,
            "action": "save",
        }
        first = self.post_json("/api/v1/feedback", payload).json()
        second = self.post_json("/api/v1/feedback", payload).json()
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(second["idempotent_replay"])
        self.assertEqual(Interaction.objects.filter(user=self.user).count(), 1)

        self.post_json(
            "/api/v1/feedback",
            {
                **payload,
                "idempotency_key": "fb-test-2",
                "action": "unsave",
            },
        )
        self.post_json(
            "/api/v1/feedback",
            {
                **payload,
                "idempotency_key": "fb-test-3",
                "action": "save",
            },
        )
        restaurant_id = int(item_id.split("-")[-1])
        state = RestaurantState.objects.get(
            user=self.user,
            restaurant_id=restaurant_id,
        )
        self.assertTrue(state.saved)

    def test_validation_error_shape(self):
        response = self.client.post(
            "/api/v1/recommend",
            data=json.dumps({"query": ""}),
            content_type="application/json",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertEqual(data["code"], "VALIDATION_ERROR")
        self.assertIn("request_id", data)

    def test_request_idempotency_window(self):
        payload = {
            "query": "在家做低脂川菜",
            "client_request_id": "client-window-1",
            "options": {"max_recipes": 2, "max_restaurants": 0},
        }
        first = self.post_json("/api/v1/recommend", payload).json()
        second = self.post_json("/api/v1/recommend", payload).json()
        self.assertEqual(first["session_id"], second["session_id"])
        self.assertEqual(
            RecommendationSession.objects.filter(user=self.user).count(),
            1,
        )

        RecommendationSession.objects.filter(user=self.user).update(
            created_at=datetime.now(UTC) - timedelta(minutes=11)
        )
        third = self.post_json("/api/v1/recommend", payload).json()
        self.assertNotEqual(first["session_id"], third["session_id"])

    def test_request_idempotency_conflict(self):
        payload = {
            "query": "在家做低脂川菜",
            "client_request_id": "client-window-2",
            "options": {"max_recipes": 1, "max_restaurants": 0},
        }
        self.post_json("/api/v1/recommend", payload)
        conflict = self.post_json(
            "/api/v1/recommend",
            {**payload, "query": "附近川菜"},
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["code"], "IDEMPOTENCY_CONFLICT")

    def test_conversation_cannot_be_reused_across_users(self):
        first = self.post_json(
            "/api/v1/recommend",
            {
                "query": "在家做低脂川菜",
                "options": {"max_recipes": 1, "max_restaurants": 0},
            },
        ).json()
        other = get_user_model().objects.create_user(
            username="other",
            password="demo-password-123",
        )
        other_token = issue_tokens(other)["access_token"]
        response = self.client.post(
            "/api/v1/recommend",
            data=json.dumps(
                {
                    "query": "在家做低脂川菜",
                    "conversation_id": first["conversation_id"],
                    "options": {"max_recipes": 1, "max_restaurants": 0},
                }
            ),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {other_token}",
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "NOT_FOUND")

    def test_feedback_with_invalid_session_returns_404(self):
        response = self.post_json(
            "/api/v1/feedback",
            {
                "idempotency_key": "fb-invalid-session",
                "session_id": "not-a-uuid",
                "item_type": "restaurant",
                "item_id": f"rest-{self.restaurant_a.pk}",
                "action": "save",
            },
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "NOT_FOUND")

    def test_embedding_failure_still_returns_recipes(self):
        with patch(
            "mainapp.services.retrieval.get_embedding_provider",
            side_effect=ProviderUnavailable(
                "embedding unavailable",
                provider="embedding",
            ),
        ):
            response = self.post_json(
                "/api/v1/recommend",
                {
                    "query": "在家做低脂川菜",
                    "options": {"max_recipes": 3, "max_restaurants": 0},
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.json()["recipes"]), 1)

    def test_content_failure_is_partial_error(self):
        with patch(
            "mainapp.services.recommendation.get_content_provider",
            side_effect=ProviderUnavailable(
                "content unavailable",
                provider="content",
            ),
        ):
            response = self.post_json(
                "/api/v1/recommend",
                {
                    "query": "附近川菜",
                    "options": {
                        "max_recipes": 0,
                        "max_restaurants": 2,
                        "include_content": True,
                    },
                },
            )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreaterEqual(len(data["restaurants"]), 1)
        self.assertEqual(data["partial_errors"][0]["provider"], "content")

    def test_restaurant_feedback_does_not_change_recipe_scores(self):
        payload = {
            "query": "在家做低脂川菜",
            "options": {"max_recipes": 5, "max_restaurants": 0},
        }
        before = self.post_json("/api/v1/recommend", payload).json()
        before_scores = {
            item["id"]: item["score"] for item in before["recipes"]
        }
        restaurant = Restaurant.objects.first()
        self.post_json(
            "/api/v1/feedback",
            {
                "idempotency_key": "fb-domain-isolation",
                "item_type": "restaurant",
                "item_id": f"rest-{restaurant.pk}",
                "action": "save",
            },
        )
        self.client.put(
            f"/api/v1/restaurants/{restaurant.pk}/status",
            data=json.dumps({"status": "want_to_go"}),
            content_type="application/json",
            **self.auth_headers(),
        )
        after = self.post_json("/api/v1/recommend", payload).json()
        after_scores = {
            item["id"]: item["score"] for item in after["recipes"]
        }
        self.assertEqual(before_scores, after_scores)

    def test_feedback_signals_are_domain_scoped(self):
        restaurant = Restaurant.objects.first()
        Interaction.objects.create(
            user=self.user,
            idempotency_key="fb-signal-scope",
            item_type="restaurant",
            item_id=f"rest-{restaurant.pk}",
            action="save",
        )
        RestaurantState.objects.create(
            user=self.user,
            restaurant=restaurant,
            visit_status="want_to_go",
        )
        recipe_signals = feedback_signals(self.user, "recipe")
        restaurant_signals = feedback_signals(self.user, "restaurant")
        self.assertEqual(recipe_signals["direct"], {})
        self.assertIn(f"rest-{restaurant.pk}", restaurant_signals["direct"])

    def test_positive_feedback_raises_restaurant_score(self):
        candidates = [
            {
                "restaurant": self.restaurant_a,
                "distance_m": 1200,
                "semantic": 0.6,
            },
            {
                "restaurant": self.restaurant_b,
                "distance_m": 1800,
                "semantic": 0.6,
            },
        ]
        slots = {"budget_per_person": 80, "party_size": 2}
        base = rank_restaurants(candidates, self.profile, slots, 2)
        boosted = rank_restaurants(
            candidates,
            self.profile,
            slots,
            2,
            feedback={
                "direct": {f"rest-{self.restaurant_b.pk}": 0.2},
                "liked_cuisines": set(),
                "liked_tags": set(),
                "disliked_cuisines": set(),
                "disliked_tags": set(),
            },
        )
        base_by_id = {
            item["restaurant"].pk: item["score"] for item in base
        }
        boosted_by_id = {
            item["restaurant"].pk: item["score"] for item in boosted
        }
        self.assertGreater(
            boosted_by_id[self.restaurant_b.pk],
            base_by_id[self.restaurant_b.pk],
        )


class DetailAndGeoTests(ApiBaseTest):
    def test_recipe_and_restaurant_detail(self):
        recipe = self.client.get(
            f"/api/v1/recipes/{self.safe_recipe.pk}",
            **self.auth_headers(),
        )
        self.assertEqual(recipe.status_code, 200)
        self.assertIn("ingredients", recipe.json()["item"])
        self.assertIn("nutrition", recipe.json()["item"])

        restaurant = self.client.get(
            f"/api/v1/restaurants/{self.restaurant_c.pk}",
            **self.auth_headers(),
        )
        self.assertEqual(restaurant.status_code, 200)
        data = restaurant.json()
        self.assertEqual(data["item"]["business_status"], "unknown")
        self.assertIn("content_links", data)
        self.assertIn("visit_records", data)

    def test_content_links(self):
        response = self.client.get(
            f"/api/v1/content/links?item_type=restaurant&item_id=rest-{self.restaurant_a.pk}",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 200)
        items = response.json()["items"]
        self.assertGreaterEqual(len(items), 1)
        self.assertEqual(items[0]["platform"], "bilibili")
        self.assertTrue(items[0]["url"].startswith("https://www.bilibili.com/"))

    def test_geo_poi_search_and_degraded_fallback(self):
        response = self.client.get(
            "/api/v1/geo/poi?lat=30.2084&lng=120.2115&radius_m=3000&keyword=川菜",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreaterEqual(len(data["items"]), 1)
        self.assertEqual(data["source"], "mock")

        with patch(
            "mainapp.services.geo.get_map_provider",
            side_effect=ProviderTimeout("地图超时", provider="map"),
        ):
            degraded = self.client.get(
                "/api/v1/geo/poi?lat=30.2084&lng=120.2115&radius_m=3000",
                **self.auth_headers(),
            )
        self.assertEqual(degraded.status_code, 200)
        self.assertTrue(degraded.json()["degraded"])
        self.assertGreaterEqual(len(degraded.json()["items"]), 1)

    def test_route_success_and_degraded_fallback(self):
        payload = {
            "origin": {
                "lat": 30.2084,
                "lng": 120.2115,
                "coord_system": "gcj02",
                "source": "browser",
            },
            "destination": {
                "poi_id": self.restaurant_a.amap_poi_id,
                "location": {
                    "lat": self.restaurant_a.lat,
                    "lng": self.restaurant_a.lng,
                    "coord_system": "gcj02",
                    "source": "poi",
                },
            },
            "mode": "walking",
        }
        response = self.post_json("/api/v1/geo/route", payload)
        self.assertEqual(response.status_code, 200)
        self.assertGreater(response.json()["distance_m"], 0)

        with patch(
            "mainapp.services.geo.get_map_provider",
            side_effect=ProviderTimeout("地图超时", provider="map"),
        ):
            degraded = self.post_json("/api/v1/geo/route", payload)
        self.assertEqual(degraded.status_code, 200)
        self.assertTrue(degraded.json()["degraded"])
        self.assertEqual(degraded.json()["source"], "none")

    def test_sessions_and_metrics(self):
        self.post_json(
            "/api/v1/recommend",
            {
                "query": "附近川菜",
                "options": {"max_recipes": 0, "max_restaurants": 2},
            },
        )
        sessions = self.client.get(
            "/api/v1/sessions?page=1&page_size=1&intent=restaurant",
            **self.auth_headers(),
        )
        self.assertEqual(sessions.status_code, 200)
        data = sessions.json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(len(data["items"]), 1)
        self.assertFalse(data["has_next"])

        metrics = self.client.get(
            "/api/v1/metrics/summary",
            **self.auth_headers(),
        )
        self.assertEqual(metrics.status_code, 200)
        self.assertEqual(metrics.json()["sessions_total"], 1)

    def test_visit_records_include_blogger_review_and_video(self):
        RestaurantVisitRecord.objects.create(
            restaurant=self.restaurant_a,
            blogger_name="阿岚吃杭州",
            visited_at=datetime(2026, 11, 2, 12, 0, tzinfo=UTC),
            rating=5,
            review="招牌菜稳定，晚市排队约二十分钟。",
            video={
                "platform": "bilibili",
                "title": "巷里川小馆 探店",
                "url": "https://search.bilibili.com/all?keyword=巷里川小馆",
                "cover_url": None,
                "published_at": "2026-11-03T12:00:00Z",
                "duration_s": 486,
            },
        )
        response = self.client.get(
            f"/api/v1/restaurants/{self.restaurant_a.pk}/visit-records",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 200)
        item = response.json()["items"][0]
        self.assertEqual(item["blogger_name"], "阿岚吃杭州")
        self.assertEqual(item["rating"], 5)
        self.assertIn("招牌菜稳定", item["review"])
        self.assertEqual(item["video"]["platform"], "bilibili")
        self.assertTrue(item["video"]["url"].startswith("https://search.bilibili.com/"))

        detail = self.client.get(
            f"/api/v1/restaurants/{self.restaurant_a.pk}",
            **self.auth_headers(),
        )
        self.assertEqual(detail.json()["user_status"], "none")
        self.assertEqual(len(detail.json()["visit_records"]), 1)


class AmapProviderTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_search_normalizes_amap_poi(self):
        provider = AmapMapProvider(key="test-key", timeout=1, city="杭州")
        payload = {
            "status": "1",
            "pois": [
                {
                    "id": "B0AMAP0001",
                    "name": "江南小馆",
                    "type": "餐饮服务;中餐厅;江浙菜",
                    "address": "滨江区江南大道 1 号",
                    "location": "120.211500,30.208400",
                    "cityname": "杭州市",
                    "tel": "0571-88000000",
                    "tag": "包间,适合聚餐",
                    "biz_ext": {
                        "rating": "4.7",
                        "cost": "88.00",
                        "open_time": "10:30-14:00;17:00-22:00",
                    },
                    "photos": [{"url": "https://example.com/cover.jpg"}],
                }
            ],
        }
        with patch.object(provider, "_get_json", return_value=payload):
            pois = provider.search_pois(
                "",
                GeoPoint(30.2084, 120.2115),
                3000,
            )
        self.assertEqual(len(pois), 1)
        poi = pois[0]
        self.assertEqual(poi.poi_id, "B0AMAP0001")
        self.assertEqual(poi.category, "江浙菜")
        self.assertAlmostEqual(poi.lat, 30.2084)
        self.assertAlmostEqual(poi.lng, 120.2115)
        self.assertEqual(poi.rating, 4.7)
        self.assertEqual(poi.avg_cost, 88.0)
        self.assertEqual(poi.image_url, "https://example.com/cover.jpg")
        self.assertEqual(len(poi.business_hours), 2)
        self.assertEqual(poi.source, "amap")

    def test_route_normalizes_polyline_and_steps(self):
        provider = AmapMapProvider(key="test-key", timeout=1)
        payload = {
            "status": "1",
            "route": {
                "paths": [
                    {
                        "distance": "820",
                        "duration": "600",
                        "steps": [
                            {
                                "instruction": "向东步行 300 米",
                                "distance": "300",
                                "duration": "240",
                                "polyline": "120.211500,30.208400;120.214000,30.208400",
                            }
                        ],
                    }
                ]
            },
        }
        with patch.object(provider, "_get_json", return_value=payload):
            route = provider.plan_route(
                GeoPoint(30.2084, 120.2115),
                GeoPoint(30.2085, 120.2140),
                "walking",
            )
        self.assertEqual(route.distance_m, 820)
        self.assertEqual(route.duration_s, 600)
        self.assertEqual(route.source, "amap")
        self.assertIn("120.211500,30.208400", route.polyline)
        self.assertEqual(route.steps[0]["instruction"], "向东步行 300 米")

    def test_missing_key_raises_unavailable(self):
        provider = AmapMapProvider(key="", timeout=1)
        with self.assertRaises(ProviderUnavailable):
            provider.search_pois("", GeoPoint(30.2084, 120.2115), 3000)
