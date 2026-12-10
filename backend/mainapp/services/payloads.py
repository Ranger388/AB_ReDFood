from datetime import UTC

from django.conf import settings

from mainapp.providers import ContentRecord

from .explanation import DISCLAIMER


def iso_datetime(value) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def evidence(source: str, label: str, ref: str, url: str | None = None) -> dict:
    return {"source": source, "label": label, "ref": ref, "url": url}


def profile_payload(profile, constraints=None) -> dict:
    goals = []
    if constraints is not None:
        goals = [
            constraint.code
            for constraint in constraints
            if constraint.active
            and (constraint.type == "goal" or constraint.severity == "goal")
        ]
    goals = list(dict.fromkeys([*(profile.health_goals or []), *goals]))
    return {
        "id": str(profile.user_id),
        "nickname": profile.nickname,
        "city": profile.city,
        "location": {
            "lat": profile.lat,
            "lng": profile.lng,
            "coord_system": profile.coord_system,
            "source": "profile",
        },
        "budget_per_person": (
            float(profile.budget_per_person)
            if profile.budget_per_person is not None
            else None
        ),
        "budget_level": profile.budget_level,
        "spice_level": profile.spice_level,
        "cuisines": profile.cuisines,
        "cooking_skill": profile.cooking_skill,
        "household_size": profile.household_size,
        "default_radius_m": profile.default_radius_m,
        "health_goals": goals,
        "created_at": iso_datetime(profile.created_at),
        "updated_at": iso_datetime(profile.updated_at),
    }


def constraint_payload(constraint) -> dict:
    return {
        "id": str(constraint.pk),
        "code": constraint.code,
        "name": constraint.name,
        "type": constraint.type,
        "severity": constraint.severity,
        "active": constraint.active,
        "source": constraint.source,
        "note": constraint.note,
        "created_at": iso_datetime(constraint.created_at),
        "updated_at": iso_datetime(constraint.updated_at),
    }


def content_link_payload(record: ContentRecord) -> dict:
    return {
        "platform": record.platform,
        "title": record.title,
        "summary": record.summary,
        "cover_url": record.cover_url,
        "url": record.url,
        "fetched_at": iso_datetime(record.fetched_at),
    }


def visit_record_payload(record) -> dict:
    return {
        "id": f"visit_{record.pk}",
        "restaurant_id": f"rest-{record.restaurant_id}",
        "status": record.status,
        "blogger_name": record.blogger_name,
        "visited_at": iso_datetime(record.visited_at),
        "rating": record.rating,
        "review": record.review,
        "video": record.video or None,
    }


def recipe_payload(
    recipe,
    *,
    score: float,
    breakdown: dict,
    reason: str,
    constraints,
    passed: bool = True,
    extra_evidence: list[dict] | None = None,
) -> dict:
    ingredients = []
    for link in recipe.recipe_ingredients.all():
        ingredient = link.ingredient
        ingredients.append(
            {
                "name": ingredient.name,
                "amount": float(link.amount) if link.amount is not None else None,
                "amount_text": link.amount_text,
                "unit": link.unit,
                "optional": link.optional,
                "allergens": [
                    allergen.code for allergen in ingredient.allergens.all()
                ],
            }
        )

    nutrition = getattr(recipe, "nutrition", None)
    nutrition_payload = {
        "kcal": nutrition.kcal if nutrition else None,
        "protein_g": nutrition.protein_g if nutrition else None,
        "fat_g": nutrition.fat_g if nutrition else None,
        "carb_g": nutrition.carb_g if nutrition else None,
        "fiber_g": nutrition.fiber_g if nutrition else None,
        "sugar_g": nutrition.sugar_g if nutrition else None,
        "sodium_mg": nutrition.sodium_mg if nutrition else None,
        "purine_mg": nutrition.purine_mg if nutrition else None,
    }
    applied = [
        constraint.code
        for constraint in constraints
        if constraint.active
        and (constraint.severity == "hard" or constraint.type == "goal")
    ]
    hard_applied = [
        constraint.code
        for constraint in constraints
        if constraint.active
        and (
            constraint.severity == "hard"
            or constraint.type in {"allergy", "condition", "avoidance"}
        )
    ]
    evidence_items = [
        evidence(
            "recipe_db",
            f"食谱库：{recipe.title}",
            f"recipe:{recipe.pk}",
            recipe.source_url,
        )
    ]
    if applied:
        evidence_items.append(
            evidence(
                "health_rule",
                f"健康约束：{', '.join(applied)}",
                f"constraint:{','.join(applied)}",
            )
        )
    evidence_items.extend(extra_evidence or [])

    return {
        "id": f"recipe-{recipe.pk}",
        "type": "recipe",
        "title": recipe.title,
        "summary": recipe.summary,
        "cuisine": recipe.cuisine,
        "difficulty": recipe.difficulty,
        "cook_time_min": recipe.cook_time_min,
        "servings": recipe.servings,
        "image_url": recipe.image_url,
        "tags": recipe.tags,
        "score": score,
        "score_breakdown": breakdown,
        "reason": reason,
        "evidence": evidence_items,
        "ingredients": ingredients,
        "steps": recipe.steps,
        "nutrition": nutrition_payload,
        "constraint_check": {
            "passed": passed,
            "hard_constraints_applied": list(dict.fromkeys(hard_applied)),
            "excluded_ingredients": [],
        },
        "disclaimer": DISCLAIMER,
        "is_demo": recipe.is_demo,
        "data_freshness": {
            "source_updated_at": iso_datetime(
                recipe.source_updated_at or recipe.updated_at
            ),
            "is_cached": False,
        },
    }


def restaurant_payload(
    restaurant,
    *,
    distance_m: int,
    score: float,
    breakdown: dict,
    reason: str,
    content_links: list[ContentRecord] | None = None,
) -> dict:
    poi_source = "restaurant_seed" if restaurant.is_demo else "amap_poi"
    poi_label = (
        f"种子餐馆：{restaurant.name}"
        if restaurant.is_demo
        else f"高德 POI：{restaurant.name}"
    )
    return {
        "id": f"rest-{restaurant.pk}",
        "type": "restaurant",
        "title": restaurant.name,
        "amap_poi_id": restaurant.amap_poi_id,
        "category": restaurant.category,
        "address": restaurant.address,
        "city": restaurant.city,
        "phone": restaurant.phone,
        "location": {
            "lat": restaurant.lat,
            "lng": restaurant.lng,
            "coord_system": "gcj02",
            "source": "poi",
        },
        "rating": restaurant.rating,
        "avg_cost": (
            float(restaurant.avg_cost)
            if restaurant.avg_cost is not None
            else None
        ),
        "price_level": restaurant.price_level,
        "business_status": restaurant.business_status,
        "business_hours": restaurant.business_hours,
        "distance_m": distance_m,
        "tags": restaurant.tags,
        "image_url": restaurant.image_url,
        "score": score,
        "score_breakdown": breakdown,
        "reason": reason,
        "evidence": [
            evidence(
                poi_source,
                poi_label,
                f"poi:{restaurant.amap_poi_id}",
            )
        ],
        "route_summary": {},
        "content_links": [
            content_link_payload(record) for record in (content_links or [])
        ],
        "is_demo": restaurant.is_demo,
        "data_freshness": {
            "source_updated_at": iso_datetime(
                restaurant.last_synced_at or restaurant.updated_at
            ),
            "is_cached": False,
        },
    }


def map_state(reason: str | None = None) -> dict:
    live_mode = settings.PROVIDER_MODE != "mock"
    return {
        "provider": settings.MAP_PROVIDER if live_mode else "mock",
        "available": reason is None,
        "key_present": bool(getattr(settings, "AMAP_WEB_KEY", "")),
        "reason": reason,
    }


def trace_event(
    agent: str,
    label: str,
    status: str,
    detail: str,
    *,
    started_at=None,
    ended_at=None,
    duration_ms: int | None = None,
) -> dict:
    return {
        "agent": agent,
        "label": label,
        "status": status,
        "detail": detail,
        "started_at": iso_datetime(started_at),
        "ended_at": iso_datetime(ended_at),
        "duration_ms": duration_ms,
    }


def session_summary(session) -> dict:
    return {
        "id": str(session.id),
        "title": session.title,
        "query": session.query,
        "intent": session.intent,
        "result_count": session.result_count,
        "degraded": session.degraded,
        "created_at": iso_datetime(session.created_at),
        "latency_ms": session.latency_ms,
    }


def recommendation_result(
    *,
    session_id: str,
    request_id: str,
    conversation_id: str,
    intent: str,
    confidence: float,
    decision: str,
    location_fallback: bool,
    degraded: bool,
    degraded_reasons: list[dict],
    partial_errors: list[dict],
    constraints_applied: list[str],
    timings: dict,
    recipes: list[dict],
    restaurants: list[dict],
    trace: list[dict],
    map_payload: dict,
    generated_at,
) -> dict:
    return {
        "session_id": session_id,
        "request_id": request_id,
        "conversation_id": conversation_id,
        "intent": intent,
        "confidence": confidence,
        "decision_summary": decision,
        "location_fallback": location_fallback,
        "degraded": degraded,
        "degraded_reasons": degraded_reasons,
        "partial_errors": partial_errors,
        "constraints_applied": list(dict.fromkeys(constraints_applied)),
        "timings": timings,
        "recipes": recipes,
        "restaurants": restaurants,
        "trace": trace,
        "map_state": map_payload,
        "generated_at": iso_datetime(generated_at),
    }
