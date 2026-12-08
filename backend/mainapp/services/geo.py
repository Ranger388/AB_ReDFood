from django.core.exceptions import ValidationError
from django.utils import timezone

from mainapp.models import RecommendationSession, Restaurant, RoutePlan
from mainapp.providers import (
    GeoPoint,
    PoiRecord,
    ProviderError,
    get_map_provider,
    haversine_m,
)

from .payloads import iso_datetime
from .profile import ensure_profile

DEFAULT_LOCATION = GeoPoint(30.2084, 120.2115, source="city_center")


def resolve_location(location: dict | None, profile) -> tuple[GeoPoint, bool]:
    if location and location.get("lat") is not None and location.get("lng") is not None:
        return (
            GeoPoint(
                float(location["lat"]),
                float(location["lng"]),
                coord_system=location.get("coord_system", "gcj02"),
                source=location.get("source", "browser"),
            ),
            False,
        )
    if profile.lat is not None and profile.lng is not None:
        return (
            GeoPoint(profile.lat, profile.lng, source="profile"),
            True,
        )
    return DEFAULT_LOCATION, True


def _poi_item(poi: PoiRecord, origin: GeoPoint) -> dict:
    return {
        "poi_id": poi.poi_id,
        "name": poi.name,
        "category": poi.category,
        "address": poi.address,
        "city": poi.city,
        "location": {
            "lat": poi.lat,
            "lng": poi.lng,
            "coord_system": "gcj02",
            "source": "poi",
        },
        "rating": poi.rating,
        "avg_cost": poi.avg_cost,
        "business_status": poi.business_status,
        "business_hours": poi.business_hours,
        "distance_m": haversine_m(origin, GeoPoint(poi.lat, poi.lng)),
        "source": poi.source,
        "updated_at": iso_datetime(poi.updated_at or timezone.now()),
    }


def _restaurant_item(restaurant: Restaurant, origin: GeoPoint) -> dict:
    poi = PoiRecord(
        poi_id=restaurant.amap_poi_id,
        name=restaurant.name,
        category=restaurant.category,
        address=restaurant.address,
        city=restaurant.city,
        lat=restaurant.lat,
        lng=restaurant.lng,
        rating=restaurant.rating,
        avg_cost=(
            float(restaurant.avg_cost)
            if restaurant.avg_cost is not None
            else None
        ),
        business_status=restaurant.business_status,
        phone=restaurant.phone,
        business_hours=restaurant.business_hours,
        tags=restaurant.tags,
        source="seed",
        updated_at=restaurant.last_synced_at or restaurant.updated_at,
    )
    return _poi_item(poi, origin)


def search_pois(
    user,
    *,
    lat: float | None,
    lng: float | None,
    radius_m: int,
    keyword: str,
    category: str | None,
    open_now: bool,
    page: int,
    page_size: int,
) -> dict:
    profile = ensure_profile(user)
    location, fallback = resolve_location(
        {"lat": lat, "lng": lng, "source": "browser"} if lat is not None else None,
        profile,
    )

    degraded = False
    cached_at = None
    source = "amap"
    try:
        map_provider = get_map_provider()
        source = map_provider.name
        pois = map_provider.search_pois(keyword, location, radius_m, limit=100)
    except ProviderError:
        degraded = True
        source = "cache"
        pois = []

    if pois:
        items = [_poi_item(poi, location) for poi in pois]
        cached_at = iso_datetime(pois[0].updated_at)
    else:
        items = [
            _restaurant_item(restaurant, location)
            for restaurant in Restaurant.objects.all()[:100]
        ]
        source = "seed"

    if category:
        items = [
            item
            for item in items
            if category in item["category"] or category in item["name"]
        ]
    if keyword:
        items = [
            item
            for item in items
            if keyword in item["name"] or keyword in item["category"]
        ]
    if open_now:
        items = [
            item
            for item in items
            if item["business_status"] == "open"
        ]

    items.sort(key=lambda item: item["distance_m"])
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "items": items[start:end],
        "source": source,
        "degraded": degraded,
        "cached_at": cached_at,
        "location_fallback": fallback,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": end < total,
    }


def plan_route(user, data: dict) -> dict:
    origin_data = data.get("origin") or {}
    destination_data = data.get("destination") or {}
    destination_location = destination_data.get("location") or destination_data
    origin = GeoPoint(
        float(origin_data.get("lat")),
        float(origin_data.get("lng")),
        coord_system=origin_data.get("coord_system", "gcj02"),
        source=origin_data.get("source", "browser"),
    )
    destination = GeoPoint(
        float(destination_location.get("lat")),
        float(destination_location.get("lng")),
        coord_system=destination_location.get("coord_system", "gcj02"),
        source=destination_location.get("source", "poi"),
    )
    mode = data["mode"]
    session = None
    if data.get("session_id"):
        try:
            session = RecommendationSession.objects.filter(
                pk=data["session_id"],
                user=user,
            ).first()
        except (ValidationError, ValueError):
            session = None

    try:
        route = get_map_provider().plan_route(origin, destination, mode)
    except ProviderError as exc:
        return {
            "route_id": None,
            "mode": mode,
            "distance_m": None,
            "duration_s": None,
            "polyline": None,
            "steps": [],
            "source": "none",
            "degraded": True,
            "cached_at": None,
            "error": {"code": exc.code, "message": "路线服务暂不可用，请稍后重试"},
        }

    plan = RoutePlan.objects.create(
        user=user,
        session=session,
        mode=mode,
        origin={
            "lat": origin.lat,
            "lng": origin.lng,
            "coord_system": origin.coord_system,
            "source": origin.source,
        },
        destination={
            "lat": destination.lat,
            "lng": destination.lng,
            "coord_system": destination.coord_system,
            "source": destination.source,
        },
        distance_m=route.distance_m,
        duration_s=route.duration_s,
        polyline=route.polyline,
        steps=route.steps,
        source=route.source,
    )
    return {
        "route_id": f"route_{plan.pk}",
        "mode": route.mode,
        "origin": {
            "lat": origin.lat,
            "lng": origin.lng,
            "coord_system": origin.coord_system,
            "source": origin.source,
        },
        "destination": {
            "lat": destination.lat,
            "lng": destination.lng,
            "coord_system": destination.coord_system,
            "source": destination.source,
        },
        "distance_m": route.distance_m,
        "duration_s": route.duration_s,
        "polyline": route.polyline,
        "steps": route.steps,
        "source": route.source,
        "degraded": False,
        "cached_at": None,
    }
