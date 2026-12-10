import math
import re
from datetime import UTC, datetime
from decimal import Decimal

from mainapp.models import Recipe, Restaurant
from mainapp.providers import (
    GeoPoint,
    PoiRecord,
    ProviderError,
    get_embedding_provider,
    get_map_provider,
    haversine_m,
)
from mainapp.services.visit_records import ensure_visit_records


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


def _upsert_poi_restaurants(pois: list[PoiRecord]) -> None:
    now = datetime.now(UTC)
    for poi in pois:
        cost = Decimal(str(poi.avg_cost)) if poi.avg_cost is not None else None
        if cost is None:
            price_level = "medium"
        elif cost < 60:
            price_level = "low"
        elif cost >= 120:
            price_level = "high"
        else:
            price_level = "medium"
        restaurant, _ = Restaurant.objects.update_or_create(
            amap_poi_id=poi.poi_id,
            defaults={
                "name": poi.name,
                "category": poi.category,
                "address": poi.address,
                "city": poi.city or "杭州",
                "lat": poi.lat,
                "lng": poi.lng,
                "phone": poi.phone,
                "rating": poi.rating,
                "avg_cost": cost,
                "price_level": price_level,
                "business_status": poi.business_status,
                "business_hours": poi.business_hours,
                "tags": poi.tags,
                "image_url": poi.image_url,
                "last_synced_at": poi.updated_at or now,
                "is_demo": False,
            },
        )
        ensure_visit_records(restaurant)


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
    provider_pois: list[PoiRecord] | None = None,
) -> list[dict]:
    if provider_pois is None:
        provider_pois = restaurant_provider_pois(
            slots,
            location,
            radius_m=radius_m,
        )
    provider_ids = {poi.poi_id for poi in provider_pois}
    if provider_pois:
        _upsert_poi_restaurants(provider_pois)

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


def restaurant_provider_pois(
    slots: dict,
    location: GeoPoint,
    *,
    radius_m: int,
    timeout: float | None = None,
) -> list[PoiRecord]:
    provider_query = (slots.get("cuisine") or "").strip()
    return get_map_provider().search_pois(
        provider_query,
        location,
        radius_m,
        limit=60,
        timeout=timeout,
    )
