import hashlib
import json
import time
import uuid
from datetime import UTC, datetime, timedelta

from django.db import transaction
from django.utils import timezone

from mainapp.exceptions import ApiError
from mainapp.models import (
    Conversation,
    Message,
    RecommendationItem,
    RecommendationSession,
    Restaurant,
)
from mainapp.providers import (
    GeoPoint,
    ProviderError,
    get_content_provider,
    haversine_m,
)

from .explanation import (
    decision_summary as build_decision_summary,
)
from .explanation import (
    recipe_reason,
    restaurant_reason,
)
from .feedback_signals import feedback_signals, restaurant_state_signals
from .geo import resolve_location
from .intent import detect_intent
from .payloads import (
    map_state,
    profile_payload,
    recipe_payload,
    recommendation_result,
    restaurant_payload,
    trace_event,
)
from .profile import ensure_profile
from .ranking import rank_recipes, rank_restaurants
from .retrieval import recipe_candidates, restaurant_candidates
from .rules import active_constraints, apply_hard_constraints, constraint_codes


def _fingerprint(payload: dict) -> str:
    relevant = {
        "query": payload.get("query"),
        "conversation_id": payload.get("conversation_id"),
        "location": payload.get("location"),
        "client_context": payload.get("client_context"),
        "options": payload.get("options"),
    }
    encoded = json.dumps(
        relevant,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _conversation_for(user, conversation_id: str | None) -> Conversation:
    if conversation_id:
        conversation = Conversation.objects.filter(
            user=user,
            session_key=conversation_id,
        ).first()
        if conversation:
            return conversation
        if Conversation.objects.filter(session_key=conversation_id).exists():
            raise ApiError("NOT_FOUND", "会话不存在", status_code=404)
        return Conversation.objects.create(
            user=user,
            session_key=conversation_id,
            title="",
        )
    return Conversation.objects.create(
        user=user,
        session_key=f"conv_{uuid.uuid4().hex[:16]}",
        title="",
    )


def _fallback_restaurants(
    query: str,
    slots: dict,
    location: GeoPoint,
    radius_m: int,
    limit: int,
) -> list[dict]:
    results = []
    for restaurant in Restaurant.objects.all()[:160]:
        distance = haversine_m(
            location,
            GeoPoint(restaurant.lat, restaurant.lng, source="poi"),
        )
        if distance <= radius_m:
            results.append(
                {
                    "restaurant": restaurant,
                    "distance_m": distance,
                    "semantic": 0.35,
                }
            )
    results.sort(key=lambda item: item["distance_m"])
    return results[:limit]


def _trace(
    trace: list[dict],
    agent: str,
    label: str,
    detail: str,
    started: datetime,
    duration_ms: int,
) -> None:
    trace.append(
        trace_event(
            agent,
            label,
            "done",
            detail,
            started_at=started,
            ended_at=datetime.now(UTC),
            duration_ms=duration_ms,
        )
    )


def run_recommendation(user, payload: dict, *, request_id: str) -> dict:
    total_started = time.perf_counter()
    fingerprint = _fingerprint(payload)
    client_request_id = payload.get("client_request_id") or None

    if client_request_id:
        window_start = timezone.now() - timedelta(minutes=10)
        existing = RecommendationSession.objects.filter(
            user=user,
            client_request_id=client_request_id,
            created_at__gte=window_start,
        ).first()
        if existing:
            if existing.request_fingerprint != fingerprint:
                raise ApiError(
                    "IDEMPOTENCY_CONFLICT",
                    "同一个 client_request_id 对应了不同请求",
                    status_code=409,
                )
            return {
                "session": existing,
                "result": existing.result_snapshot,
                "trace": existing.result_snapshot.get("trace", []),
                "replay": True,
            }

    profile = ensure_profile(user)
    constraints = list(active_constraints(user))
    conversation = _conversation_for(user, payload.get("conversation_id"))
    query = payload["query"].strip()
    if not conversation.title:
        conversation.title = query[:30]
        conversation.save(update_fields=["title", "updated_at"])

    trace: list[dict] = []
    timings: dict[str, int] = {
        "intent_ms": 0,
        "profile_ms": 0,
        "recipe_ms": 0,
        "restaurant_ms": 0,
        "geo_ms": 0,
        "ranking_ms": 0,
        "explain_ms": 0,
        "total_ms": 0,
    }
    degraded_reasons: list[dict] = []
    partial_errors: list[dict] = []

    started = datetime.now(UTC)
    start = time.perf_counter()
    intent = detect_intent(
        query,
        client_context=payload.get("client_context"),
        options=payload.get("options"),
    )
    timings["intent_ms"] = int((time.perf_counter() - start) * 1000)
    _trace(
        trace,
        "supervisor",
        "Supervisor",
        "确定执行计划",
        started,
        timings["intent_ms"],
    )
    _trace(
        trace,
        "intent",
        "意图路由",
        f"{intent.intent} · 置信度 {intent.confidence:.2f}",
        started,
        timings["intent_ms"],
    )

    started = datetime.now(UTC)
    start = time.perf_counter()
    profile_snapshot = profile_payload(profile, constraints)
    timings["profile_ms"] = int((time.perf_counter() - start) * 1000)
    _trace(
        trace,
        "profile",
        "用户画像",
        "已加载口味、预算与人数偏好",
        started,
        timings["profile_ms"],
    )
    _trace(
        trace,
        "health_constraint",
        "健康约束",
        f"启用 {len([c for c in constraints if c.active])} 项约束",
        started,
        timings["profile_ms"],
    )

    started = datetime.now(UTC)
    start = time.perf_counter()
    location, location_fallback = resolve_location(payload.get("location"), profile)
    timings["geo_ms"] = int((time.perf_counter() - start) * 1000)
    _trace(
        trace,
        "location",
        "位置感知",
        "使用画像位置" if location_fallback else "使用浏览器定位",
        started,
        timings["geo_ms"],
    )

    slots = intent.slots
    radius_m = int(slots.get("radius_m") or profile.default_radius_m)
    recipes: list[dict] = []
    restaurants: list[dict] = []
    constraints_applied = constraint_codes(constraints)
    if intent.intent in {"recipe", "both"} and slots["max_recipes"] > 0:
        started = datetime.now(UTC)
        start = time.perf_counter()
        candidates = recipe_candidates(query, slots)
        kept, excluded = apply_hard_constraints(
            [candidate["recipe"] for candidate in candidates],
            constraints,
        )
        semantic_by_id = {
            candidate["recipe"].pk: candidate["semantic"]
            for candidate in candidates
        }
        rank_input = [
            {
                "recipe": item["recipe"],
                "semantic": semantic_by_id.get(item["recipe"].pk, 0.45),
            }
            for item in kept
        ]
        rank_start = time.perf_counter()
        recipe_feedback = feedback_signals(user, "recipe")
        ranked = rank_recipes(
            rank_input,
            profile,
            constraints,
            slots,
            slots["max_recipes"],
            feedback=recipe_feedback,
        )
        timings["ranking_ms"] += int(
            (time.perf_counter() - rank_start) * 1000
        )
        for item in ranked:
            recipe = item["recipe"]
            recipes.append(
                recipe_payload(
                    recipe,
                    score=item["score"],
                    breakdown=item["breakdown"],
                    reason=recipe_reason(recipe, profile, constraints),
                    constraints=constraints,
                )
            )
        timings["recipe_ms"] = int((time.perf_counter() - start) * 1000)
        _trace(
            trace,
            "recipe_retrieval",
            "食谱检索",
            f"召回 {len(candidates)} 条，硬约束排除 {len(excluded)} 条",
            started,
            timings["recipe_ms"],
        )

    if intent.intent in {"restaurant", "both"} and slots["max_restaurants"] > 0:
        started = datetime.now(UTC)
        start = time.perf_counter()
        try:
            candidates = restaurant_candidates(
                query,
                slots,
                location,
                radius_m=radius_m,
                limit=40,
            )
        except ProviderError as exc:
            degraded_reasons.append(
                {
                    "code": exc.code,
                    "provider": "map",
                    "message": "地图服务暂不可用，已切换到本地种子数据",
                    "cache_age_s": None,
                }
            )
            candidates = _fallback_restaurants(
                query,
                slots,
                location,
                radius_m,
                40,
            )

        rank_start = time.perf_counter()
        restaurant_feedback = feedback_signals(user, "restaurant")
        restaurant_feedback["direct"].update(
            {
                item_id: restaurant_feedback["direct"].get(item_id, 0.0) + delta
                for item_id, delta in restaurant_state_signals(user).items()
            }
        )
        ranked = rank_restaurants(
            candidates,
            profile,
            slots,
            slots["max_restaurants"],
            feedback=restaurant_feedback,
        )
        timings["ranking_ms"] += int(
            (time.perf_counter() - rank_start) * 1000
        )
        for item in ranked:
            restaurant = item["restaurant"]
            content_links = []
            if slots.get("include_content"):
                try:
                    content_links = get_content_provider().search(
                        "restaurant",
                        f"rest-{restaurant.pk}",
                        f"{restaurant.name} {restaurant.category}",
                    )
                except ProviderError as exc:
                    partial_errors.append(
                        {
                            "code": exc.code,
                            "provider": "content",
                            "message": "内容链接暂不可用，推荐结果不受影响",
                            "recoverable": True,
                        }
                    )
            restaurants.append(
                restaurant_payload(
                    restaurant,
                    distance_m=item["distance_m"],
                    score=item["score"],
                    breakdown=item["breakdown"],
                    reason=restaurant_reason(
                        restaurant,
                        item["distance_m"],
                        slots.get("budget_per_person"),
                    ),
                    content_links=content_links,
                )
            )
        timings["restaurant_ms"] = int((time.perf_counter() - start) * 1000)
        _trace(
            trace,
            "restaurant_retrieval",
            "餐馆检索",
            f"半径 {radius_m} 米，返回 {len(restaurants)} 家",
            started,
            timings["restaurant_ms"],
        )

    started = datetime.now(UTC)
    start = time.perf_counter()
    decision = build_decision_summary(
        intent.intent,
        len(recipes),
        len(restaurants),
    )
    timings["explain_ms"] = int((time.perf_counter() - start) * 1000)
    _trace(
        trace,
        "ranking",
        "个性化排序",
        "硬过滤后完成加权与 MMR 多样性重排",
        started,
        timings["ranking_ms"],
    )
    _trace(
        trace,
        "explanation",
        "推荐解释",
        "已生成可追溯理由",
        started,
        timings["explain_ms"],
    )

    total_ms = int((time.perf_counter() - total_started) * 1000)
    timings["total_ms"] = total_ms
    degraded = bool(degraded_reasons)
    map_reason = None
    if degraded_reasons:
        map_reason = {
            "MAP_KEY_MISSING": "map_key_missing",
            "PROVIDER_TIMEOUT": "provider_timeout",
            "PROVIDER_UNAVAILABLE": "provider_timeout",
        }.get(degraded_reasons[0]["code"], "provider_timeout")
    result = recommendation_result(
        session_id="pending",
        request_id=request_id,
        conversation_id=conversation.session_key,
        intent=intent.intent,
        confidence=intent.confidence,
        decision=decision,
        location_fallback=location_fallback,
        degraded=degraded,
        degraded_reasons=degraded_reasons,
        partial_errors=partial_errors,
        constraints_applied=constraints_applied,
        timings=timings,
        recipes=recipes,
        restaurants=restaurants,
        trace=trace,
        map_payload=map_state(map_reason),
        generated_at=timezone.now(),
    )

    with transaction.atomic():
        session = RecommendationSession.objects.create(
            user=user,
            conversation=conversation,
            client_request_id=client_request_id,
            request_fingerprint=fingerprint,
            query=query,
            title=query[:30],
            intent=intent.intent,
            confidence=intent.confidence,
            result_count=len(recipes) + len(restaurants),
            degraded=degraded,
            latency_ms=total_ms,
            status="partial" if degraded else "completed",
            result_snapshot=result,
            profile_snapshot=profile_snapshot,
            constraint_snapshot=[
                {
                    "code": constraint.code,
                    "severity": constraint.severity,
                    "active": constraint.active,
                }
                for constraint in constraints
            ],
        )
        result["session_id"] = str(session.id)
        session.result_snapshot = result
        session.save(update_fields=["result_snapshot"])

        rank = 1
        for item in recipes:
            RecommendationItem.objects.create(
                session=session,
                rank=rank,
                item_type="recipe",
                item_id=item["id"],
                score=item["score"],
                score_breakdown=item["score_breakdown"],
                reasons=[item["reason"]],
                evidence=item["evidence"],
            )
            rank += 1
        for item in restaurants:
            RecommendationItem.objects.create(
                session=session,
                rank=rank,
                item_type="restaurant",
                item_id=item["id"],
                score=item["score"],
                score_breakdown=item["score_breakdown"],
                reasons=[item["reason"]],
                evidence=item["evidence"],
            )
            rank += 1

        Message.objects.create(
            conversation=conversation,
            role="user",
            content=query,
        )
        Message.objects.create(
            conversation=conversation,
            role="assistant",
            content=decision,
        )

    return {
        "session": session,
        "result": result,
        "trace": trace,
        "replay": False,
    }
