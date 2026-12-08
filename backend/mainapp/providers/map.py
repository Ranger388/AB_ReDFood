import math
import re
from datetime import UTC, datetime
from typing import Protocol

from django.conf import settings

from .base import (
    GeoPoint,
    PoiRecord,
    ProviderTimeout,
    ProviderUnavailable,
    RouteRecord,
)


class MapProvider(Protocol):
    name: str

    def search_pois(
        self,
        query: str,
        location: GeoPoint,
        radius_m: int,
        *,
        limit: int = 40,
    ) -> list[PoiRecord]:
        ...

    def plan_route(
        self,
        origin: GeoPoint,
        destination: GeoPoint,
        mode: str,
    ) -> RouteRecord:
        ...


def haversine_m(a: GeoPoint, b: GeoPoint) -> int:
    radius = 6_371_000
    lat1 = math.radians(a.lat)
    lat2 = math.radians(b.lat)
    delta_lat = math.radians(b.lat - a.lat)
    delta_lng = math.radians(b.lng - a.lng)
    value = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lng / 2) ** 2
    )
    return int(2 * radius * math.asin(math.sqrt(value)))


_CATEGORIES = [
    "川菜",
    "家常菜",
    "粤菜",
    "江浙菜",
    "湘菜",
    "火锅",
    "日料",
    "融合菜",
    "面馆",
    "烧烤",
]
_BRANDS = [
    "巷里",
    "江南",
    "榕下",
    "灯火",
    "小满",
    "青禾",
    "山岚",
    "知味",
    "拾味",
    "晚风",
]


def build_mock_pois() -> list[PoiRecord]:
    now = datetime(2026, 12, 8, 9, 30, tzinfo=UTC)
    pois: list[PoiRecord] = []
    for index in range(40):
        category = _CATEGORIES[index % len(_CATEGORIES)]
        brand = _BRANDS[index % len(_BRANDS)]
        branch = index // len(_CATEGORIES) + 1
        status = "open"
        if index % 17 == 0:
            status = "unknown"
        elif index % 11 == 0:
            status = "closed"
        tags = [category, "四人桌"]
        if index % 2 == 0:
            tags.append("微辣可调")
        if index % 3 == 0:
            tags.append("包间")
        if index % 5 == 0:
            tags.append("环境安静")
        pois.append(
            PoiRecord(
                poi_id=f"B0DEMO{index + 1:04d}",
                name=f"{brand}{category}·{branch}号店",
                category=category,
                address=f"杭州市滨江区示例路 {88 + index} 号",
                city="杭州",
                lat=round(30.2084 + ((index % 8) - 4) * 0.003, 6),
                lng=round(120.2115 + ((index // 8) - 2) * 0.004, 6),
                rating=round(4.0 + (index % 10) * 0.09, 1),
                avg_cost=float(40 + (index % 12) * 8),
                business_status=status,
                phone=f"0571-8800{index + 1:04d}",
                business_hours=[
                    {"days": "mon-sun", "open": "11:00", "close": "14:00"},
                    {"days": "mon-sun", "open": "17:00", "close": "22:00"},
                ],
                tags=tags,
                updated_at=now,
            )
        )
    return pois


MOCK_POIS = build_mock_pois()


class MockMapProvider:
    name = "mock"

    def search_pois(
        self,
        query: str,
        location: GeoPoint,
        radius_m: int,
        *,
        limit: int = 40,
    ) -> list[PoiRecord]:
        terms = [term for term in re.split(r"\s+", query.strip()) if term]
        matches: list[tuple[int, PoiRecord]] = []
        for poi in MOCK_POIS:
            distance = haversine_m(location, GeoPoint(poi.lat, poi.lng, source="poi"))
            if distance > radius_m:
                continue
            haystack = " ".join([poi.name, poi.category, *poi.tags])
            if terms and not all(term in haystack for term in terms):
                continue
            matches.append((distance, poi))
        matches.sort(key=lambda pair: pair[0])
        return [poi for _, poi in matches[:limit]]

    def plan_route(
        self,
        origin: GeoPoint,
        destination: GeoPoint,
        mode: str,
    ) -> RouteRecord:
        if mode not in {"walking", "driving", "transit"}:
            raise ProviderTimeout("不支持的路线方式", provider=self.name)
        straight = haversine_m(origin, destination)
        factors = {
            "walking": (1.12, 1.25),
            "driving": (1.35, 8.0),
            "transit": (1.5, 3.2),
        }
        distance_factor, speed_mps = factors[mode]
        distance_m = max(1, int(straight * distance_factor))
        duration_s = max(60, int(distance_m / speed_mps))
        polyline = (
            f"{origin.lng},{origin.lat};"
            f"{destination.lng},{destination.lat}"
        )
        steps = [
            {
                "instruction": f"从起点前往目的地，全程约 {distance_m} 米",
                "distance_m": distance_m,
                "duration_s": duration_s,
            }
        ]
        return RouteRecord(
            mode=mode,
            distance_m=distance_m,
            duration_s=duration_s,
            polyline=polyline,
            steps=steps,
        )


def get_map_provider() -> MapProvider:
    if settings.PROVIDER_MODE == "mock" or settings.MAP_PROVIDER == "mock":
        return MockMapProvider()
    raise ProviderUnavailable("真实高德 Map Provider 尚未配置", provider="map")
