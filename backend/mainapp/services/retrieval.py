import math
import re

from mainapp.models import Recipe, Restaurant
from mainapp.providers import (
    GeoPoint,
    ProviderError,
    get_embedding_provider,
    get_map_provider,
    haversine_m,
)


def _cosine(left: list[float], right: list[float]) -> float:
    if not left or not right:
        return 0.0
    size = min(len(left), len(right))
    dot = sum(left[index] * right[index] for index in range(size))
    left_norm = math.sqrt(sum(left[index] ** 2 for index in range(size))) or 1.0
    right_norm = math.sqrt(sum(right[index] ** 2 for index in range(size))) or 1.0
    return max(0.0, min(1.0, (dot / (left_norm * right_norm) + 1.0) / 2.0))


def _keyword_score(text: str, terms: list[str]) -> float:
    if not terms:
        return 0.55
    hits = sum(1 for term in terms if term and term in text)
    return min(1.0, 0.35 + 0.65 * (hits / len(terms)))


def _terms(query: str) -> list[str]:
    return [term for term in re.split(r"[\s，。！？、]+", query) if len(term) >= 2]


def recipe_candidates(
    query: str,
    slots: dict,
    *,
    limit: int = 20,
) -> list[dict]:
    qs = Recipe.objects.prefetch_related(
        "recipe_ingredients__ingredient__allergens"
    ).select_related("nutrition")

    cuisine = slots.get("cuisine")
    if cuisine:
        filtered = qs.filter(cuisine=cuisine)
        qs = filtered if filtered.exists() else qs

    max_cook_time = slots.get("max_cook_time_min")
    if max_cook_time:
        filtered = qs.filter(cook_time_min__lte=max_cook_time)
        qs = filtered if filtered.exists() else qs

    terms = _terms(query)
    try:
        query_vector = get_embedding_provider().embed([query])[0]
    except ProviderError:
        query_vector = []
    results = []
    for recipe in qs[:120]:
        text = " ".join(
            [
                recipe.title,
                recipe.summary,
                recipe.cuisine,
                *recipe.tags,
            ]
        )
        keyword = _keyword_score(text, terms)
        cosine = _cosine(recipe.embedding, query_vector)
        semantic = round(0.7 * keyword + 0.3 * cosine, 4)
        results.append({"recipe": recipe, "semantic": semantic})

    results.sort(key=lambda item: item["semantic"], reverse=True)
    return results[:limit]


def restaurant_candidates(
    query: str,
    slots: dict,
    location: GeoPoint,
    *,
    radius_m: int,
    limit: int = 30,
) -> list[dict]:
    provider = get_map_provider()
    provider_pois = provider.search_pois(query, location, radius_m, limit=60)
    provider_ids = {poi.poi_id for poi in provider_pois}

    qs = Restaurant.objects.all()
    if provider_ids:
        qs = qs.filter(amap_poi_id__in=provider_ids)

    terms = _terms(query)
    cuisine = slots.get("cuisine")
    results = []
    for restaurant in qs[:160]:
        point = GeoPoint(restaurant.lat, restaurant.lng, source="poi")
        distance = haversine_m(location, point)
        if distance > radius_m:
            continue
        text = " ".join(
            [
                restaurant.name,
                restaurant.category,
                restaurant.address,
                *restaurant.tags,
            ]
        )
        if cuisine and cuisine not in text:
            continue
        semantic = _keyword_score(text, terms)
        results.append(
            {
                "restaurant": restaurant,
                "distance_m": distance,
                "semantic": round(semantic, 4),
            }
        )

    if not results:
        for restaurant in Restaurant.objects.all()[:limit]:
            point = GeoPoint(restaurant.lat, restaurant.lng, source="poi")
            results.append(
                {
                    "restaurant": restaurant,
                    "distance_m": haversine_m(location, point),
                    "semantic": 0.45,
                }
            )

    results.sort(key=lambda item: (-item["semantic"], item["distance_m"]))
    return results[:limit]
