import math
from datetime import UTC, datetime

from .rules import health_fit

RECIPE_WEIGHTS = {
    "semantic": 0.35,
    "profile_match": 0.25,
    "health_fit": 0.20,
    "time_fit": 0.10,
    "quality": 0.10,
}

RESTAURANT_WEIGHTS = {
    "semantic": 0.30,
    "profile_match": 0.25,
    "quality": 0.15,
    "proximity": 0.15,
    "context_fit": 0.10,
    "freshness": 0.05,
}


def _round(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 4)


def _profile_recipe_match(recipe, profile) -> float:
    cuisines = profile.cuisines or []
    score = 0.5 if recipe.cuisine in cuisines else 0.35
    tags = set(recipe.tags)
    if profile.spice_level == "none" and {"不辣", "清淡"} & tags:
        score += 0.2
    elif profile.spice_level == "mild" and {"微辣", "清淡"} & tags:
        score += 0.2
    elif profile.spice_level in {"medium", "hot"} and {"川菜", "湘菜"} & tags:
        score += 0.2
    if profile.cooking_skill == "beginner" and recipe.difficulty == "easy":
        score += 0.1
    elif profile.cooking_skill == "advanced" and recipe.difficulty in {"medium", "hard"}:
        score += 0.1
    return _round(score + 0.2)


def _profile_restaurant_match(restaurant, profile, budget: float | None) -> float:
    text = " ".join([restaurant.category, *restaurant.tags])
    score = 0.45
    if any(cuisine in text for cuisine in (profile.cuisines or [])):
        score += 0.25
    if profile.spice_level == "none" and "不辣" in text:
        score += 0.15
    if profile.spice_level == "mild" and ("微辣" in text or "不辣" in text):
        score += 0.15
    if budget and restaurant.avg_cost is not None:
        cost = float(restaurant.avg_cost)
        score += 0.15 * max(0.0, 1.0 - abs(cost - budget) / max(budget, 1.0))
    return _round(score)


def _time_fit(recipe, max_cook_time: int | None) -> float:
    if not max_cook_time:
        return 0.82
    if recipe.cook_time_min <= max_cook_time:
        return 1.0
    return _round(1.0 - (recipe.cook_time_min - max_cook_time) / 60.0)


def _freshness(last_synced_at) -> float:
    if last_synced_at is None:
        return 0.6
    now = datetime.now(UTC)
    age_days = max(0.0, (now - last_synced_at).total_seconds() / 86400)
    return _round(math.exp(-age_days / 7.0))


def _context_fit(restaurant, slots: dict, budget: float | None) -> float:
    score = 0.5
    if restaurant.business_status == "open":
        score += 0.25
    elif restaurant.business_status == "unknown":
        score += 0.1
    else:
        score -= 0.2

    if budget and restaurant.avg_cost is not None:
        cost = float(restaurant.avg_cost)
        score += 0.2 * max(0.0, 1.0 - abs(cost - budget) / max(budget, 1.0))
    party_size = slots.get("party_size")
    if party_size and party_size >= 4 and "四人桌" in " ".join(restaurant.tags):
        score += 0.1
    return _round(score)


def _feedback_bonus(item, item_id: str, signals: dict | None) -> float:
    if not signals:
        return 0.0
    delta = float(signals.get("direct", {}).get(item_id, 0.0))
    cuisine = getattr(item, "cuisine", "") or getattr(item, "category", "")
    tags = set(getattr(item, "tags", []) or [])
    if cuisine and cuisine in signals.get("liked_cuisines", set()):
        delta += 0.05
    if cuisine and cuisine in signals.get("disliked_cuisines", set()):
        delta -= 0.08
    if tags & signals.get("liked_tags", set()):
        delta += 0.03
    if tags & signals.get("disliked_tags", set()):
        delta -= 0.05
    return max(-0.25, min(0.25, delta))


def score_recipe(
    candidate: dict,
    profile,
    constraints,
    slots: dict,
    feedback: dict | None = None,
) -> dict:
    recipe = candidate["recipe"]
    goal_codes = [
        constraint.code
        for constraint in constraints
        if constraint.active and constraint.severity in {"goal", "soft"}
    ]
    goal_codes.extend(
        code
        for code in (profile.health_goals or [])
        if code not in goal_codes
    )
    profile_match = _profile_recipe_match(recipe, profile)
    profile_match = _round(
        profile_match
        + _feedback_bonus(recipe, f"recipe-{recipe.pk}", feedback)
    )
    breakdown = {
        "semantic": _round(candidate.get("semantic", 0.0)),
        "profile_match": profile_match,
        "health_fit": health_fit(recipe, goal_codes),
        "time_fit": _time_fit(recipe, slots.get("max_cook_time_min")),
        "quality": _round(recipe.quality_score),
    }
    score = sum(
        RECIPE_WEIGHTS[key] * breakdown[key] for key in RECIPE_WEIGHTS
    )
    return {"recipe": recipe, "score": round(score, 4), "breakdown": breakdown}


def score_restaurant(
    candidate: dict,
    profile,
    slots: dict,
    feedback: dict | None = None,
) -> dict:
    restaurant = candidate["restaurant"]
    distance = candidate["distance_m"]
    budget = slots.get("budget_per_person")
    if budget is None and profile.budget_per_person is not None:
        budget = float(profile.budget_per_person)
    profile_match = _profile_restaurant_match(restaurant, profile, budget)
    profile_match = _round(
        profile_match
        + _feedback_bonus(restaurant, f"rest-{restaurant.pk}", feedback)
    )
    breakdown = {
        "semantic": _round(candidate.get("semantic", 0.0)),
        "profile_match": profile_match,
        "quality": _round((restaurant.rating or 3.5) / 5.0),
        "proximity": _round(math.exp(-distance / 1500.0)),
        "context_fit": _context_fit(restaurant, slots, budget),
        "freshness": _freshness(restaurant.last_synced_at),
    }
    score = sum(
        RESTAURANT_WEIGHTS[key] * breakdown[key]
        for key in RESTAURANT_WEIGHTS
    )
    return {
        "restaurant": restaurant,
        "distance_m": distance,
        "score": round(score, 4),
        "breakdown": breakdown,
    }


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 0.0
    return len(left & right) / len(left | right)


def _recipe_similarity(left: dict, right: dict) -> float:
    left_recipe = left["recipe"]
    right_recipe = right["recipe"]
    tags = _jaccard(set(left_recipe.tags), set(right_recipe.tags))
    cuisine = 0.35 if left_recipe.cuisine == right_recipe.cuisine else 0.0
    return min(1.0, tags + cuisine)


def _restaurant_similarity(left: dict, right: dict) -> float:
    left_restaurant = left["restaurant"]
    right_restaurant = right["restaurant"]
    tags = _jaccard(set(left_restaurant.tags), set(right_restaurant.tags))
    category = 0.35 if left_restaurant.category == right_restaurant.category else 0.0
    return min(1.0, tags + category)


def mmr_rank(
    items: list[dict],
    *,
    similarity,
    limit: int,
    lambda_value: float = 0.7,
) -> list[dict]:
    selected = []
    remaining = list(items)
    while remaining and len(selected) < limit:
        best = None
        best_value = float("-inf")
        for candidate in remaining:
            redundancy = 0.0
            if selected:
                redundancy = max(similarity(candidate, item) for item in selected)
            value = lambda_value * candidate["score"] - (1 - lambda_value) * redundancy
            if value > best_value:
                best_value = value
                best = candidate
        selected.append(best)
        remaining.remove(best)
    return selected


def rank_recipes(
    candidates: list[dict],
    profile,
    constraints,
    slots: dict,
    limit: int,
    feedback: dict | None = None,
) -> list[dict]:
    scored = [
        score_recipe(candidate, profile, constraints, slots, feedback)
        for candidate in candidates
    ]
    scored.sort(key=lambda item: item["score"], reverse=True)
    return mmr_rank(scored, similarity=_recipe_similarity, limit=limit)


def rank_restaurants(
    candidates: list[dict],
    profile,
    slots: dict,
    limit: int,
    feedback: dict | None = None,
) -> list[dict]:
    scored = [
        score_restaurant(candidate, profile, slots, feedback)
        for candidate in candidates
    ]
    scored.sort(key=lambda item: item["score"], reverse=True)
    return mmr_rank(scored, similarity=_restaurant_similarity, limit=limit)
