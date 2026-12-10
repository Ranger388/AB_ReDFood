import hashlib
import json
import math
import re
from datetime import UTC, datetime
from datetime import time as dt_time
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.cache import cache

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
        timeout: float | None = None,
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
        timeout: float | None = None,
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


AMAP_BASE = "https://restapi.amap.com/v3"


class AmapMapProvider:
    name = "amap"

    def __init__(
        self,
        key: str | None = None,
        timeout: float | None = None,
        city: str | None = None,
    ):
        self.key = (key if key is not None else settings.AMAP_WEB_KEY).strip()
        self.timeout = timeout or getattr(settings, "AMAP_TIMEOUT", 4.0)
        self.city = city or getattr(settings, "AMAP_DEFAULT_CITY", "杭州")

    @staticmethod
    def _cache_key(prefix: str, params: dict) -> str:
        raw = json.dumps(params, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
        return f"amap:{prefix}:{digest}"

    def _get_json(self, path: str, params: dict, timeout: float | None = None) -> dict:
        if not self.key:
            raise ProviderUnavailable("高德 Web 服务 key 未配置", provider="amap")
        query = urlencode({**params, "key": self.key, "output": "json"})
        request = Request(
            f"{AMAP_BASE}{path}?{query}",
            headers={"User-Agent": "ReDFood/0.1"},
        )
        try:
            with urlopen(request, timeout=timeout or self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError) as exc:
            raise ProviderTimeout("高德服务请求超时", provider="amap") from exc
        except json.JSONDecodeError as exc:
            raise ProviderUnavailable(
                "高德服务返回了无法解析的数据",
                provider="amap",
            ) from exc
        if str(payload.get("status", "0")) != "1":
            message = str(payload.get("info") or "高德服务返回错误")
            raise ProviderUnavailable(message, provider="amap")
        return payload

    def search_pois(
        self,
        query: str,
        location: GeoPoint,
        radius_m: int,
        *,
        limit: int = 40,
        timeout: float | None = None,
    ) -> list[PoiRecord]:
        safe_limit = max(1, min(limit, 50))
        params = {
            "location": f"{location.lng:.6f},{location.lat:.6f}",
            "radius": int(radius_m),
            "types": "050000",
            "offset": 25,
            "page": 1,
            "extensions": "all",
            "sortrule": "distance",
        }
        if query.strip():
            params["keywords"] = query.strip()
        cache_key = self._cache_key("poi", {**params, "limit": safe_limit})
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

        pois: list[PoiRecord] = []
        seen: set[str] = set()
        for page in range(1, 3):
            params["page"] = page
            payload = self._get_json("/place/around", params, timeout=timeout)
            raw_items = payload.get("pois") or []
            for raw in raw_items:
                poi = self._parse_poi(raw)
                if poi is None or poi.poi_id in seen:
                    continue
                seen.add(poi.poi_id)
                pois.append(poi)
            if len(raw_items) < 25 or len(pois) >= safe_limit:
                break
        result = pois[:safe_limit]
        cache.set(cache_key, result, 300)
        return result

    def plan_route(
        self,
        origin: GeoPoint,
        destination: GeoPoint,
        mode: str,
    ) -> RouteRecord:
        paths = {
            "walking": "/direction/walking",
            "driving": "/direction/driving",
            "transit": "/direction/transit/integrated",
        }
        if mode not in paths:
            raise ProviderTimeout("不支持的路线方式", provider=self.name)
        params = {
            "origin": f"{origin.lng:.6f},{origin.lat:.6f}",
            "destination": f"{destination.lng:.6f},{destination.lat:.6f}",
        }
        if mode == "transit":
            params["city"] = self.city
        cache_key = self._cache_key("route", {**params, "mode": mode})
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

        payload = self._get_json(paths[mode], params)
        route = payload.get("route") or {}
        items = route.get("transits" if mode == "transit" else "paths") or []
        if not items:
            raise ProviderUnavailable("高德未返回可用路线", provider=self.name)
        item = items[0]
        distance_m = int(float(item.get("distance") or 0))
        duration_s = int(float(item.get("duration") or 0))
        if mode == "transit":
            steps, polyline = self._transit_steps(item)
        else:
            steps, polyline = self._path_steps(item)
        result = RouteRecord(
            mode=mode,
            distance_m=max(distance_m, 1),
            duration_s=max(duration_s, 1),
            polyline=polyline,
            steps=steps,
            source="amap",
        )
        cache.set(cache_key, result, 300)
        return result

    @classmethod
    def _parse_poi(cls, raw: dict) -> PoiRecord | None:
        point = cls._parse_location(raw.get("location"))
        if point is None:
            return None
        biz_ext = raw.get("biz_ext")
        if not isinstance(biz_ext, dict):
            biz_ext = {}
        hours = cls._parse_hours(biz_ext.get("open_time"))
        type_text = str(raw.get("type") or "").strip()
        category = type_text.split(";")[-1] if type_text else "餐馆"
        tag_text = str(raw.get("tag") or "")
        tags = [tag.strip() for tag in tag_text.split(",") if tag.strip()]
        if category and category not in tags:
            tags.insert(0, category)
        photos = raw.get("photos")
        image_url = None
        if isinstance(photos, list) and photos:
            first = photos[0]
            if isinstance(first, dict):
                image_url = first.get("url") or None
        return PoiRecord(
            poi_id=str(raw.get("id") or ""),
            name=str(raw.get("name") or "未命名餐馆"),
            category=category,
            address=str(raw.get("address") or ""),
            city=str(raw.get("cityname") or raw.get("pname") or "杭州"),
            lat=point[0],
            lng=point[1],
            rating=cls._to_float(biz_ext.get("rating")),
            avg_cost=cls._to_float(biz_ext.get("cost")),
            business_status=cls._status_from_hours(hours),
            phone=str(raw.get("tel") or ""),
            business_hours=hours,
            tags=tags[:8],
            image_url=image_url,
            source="amap",
            updated_at=datetime.now(UTC),
        )

    @staticmethod
    def _parse_location(value: object) -> tuple[float, float] | None:
        try:
            lng_text, lat_text = str(value).split(",")[:2]
            return float(lat_text), float(lng_text)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_float(value: object) -> float | None:
        try:
            text = str(value).strip()
            return float(text) if text else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _parse_hours(value: object) -> list[dict]:
        text = str(value or "").strip()
        if not text:
            return []
        hours: list[dict] = []
        for match in re.finditer(
            r"(\d{1,2}:\d{2})\s*[-~至]\s*(\d{1,2}:\d{2})",
            text,
        ):
            hours.append(
                {
                    "days": "mon-sun",
                    "open": match.group(1),
                    "close": match.group(2),
                }
            )
        return hours

    @staticmethod
    def _status_from_hours(hours: list[dict]) -> str:
        if not hours:
            return "unknown"
        now = datetime.now(ZoneInfo("Asia/Shanghai")).time()
        valid = 0
        for item in hours:
            try:
                start = dt_time.fromisoformat(item["open"])
                end = dt_time.fromisoformat(item["close"])
            except ValueError:
                continue
            valid += 1
            if start <= end and start <= now <= end:
                return "open"
            if start > end and (now >= start or now <= end):
                return "open"
        return "closed" if valid else "unknown"

    @staticmethod
    def _path_steps(path: dict) -> tuple[list[dict], str]:
        steps: list[dict] = []
        polylines: list[str] = []
        for step in path.get("steps") or []:
            instruction = str(step.get("instruction") or "")
            if instruction:
                steps.append(
                    {
                        "instruction": instruction,
                        "distance_m": int(float(step.get("distance") or 0)),
                        "duration_s": int(float(step.get("duration") or 0)),
                    }
                )
            polyline = str(step.get("polyline") or "").strip()
            if polyline:
                polylines.append(polyline)
        return steps, ";".join(polylines)

    @classmethod
    def _transit_steps(cls, transit: dict) -> tuple[list[dict], str]:
        steps: list[dict] = []
        polylines: list[str] = []
        for segment in transit.get("segments") or []:
            walking = segment.get("walking") or {}
            for step in walking.get("steps") or []:
                instruction = str(step.get("instruction") or "")
                if instruction:
                    steps.append(
                        {
                            "instruction": instruction,
                            "distance_m": int(float(step.get("distance") or 0)),
                            "duration_s": int(float(step.get("duration") or 0)),
                        }
                    )
                polyline = str(step.get("polyline") or "").strip()
                if polyline:
                    polylines.append(polyline)
            bus = segment.get("bus") or {}
            for line in bus.get("buslines") or []:
                name = str(line.get("name") or "公交")
                steps.append(
                    {
                        "instruction": f"乘坐 {name}",
                        "distance_m": int(float(line.get("distance") or 0)),
                        "duration_s": 0,
                    }
                )
                polyline = str(line.get("polyline") or "").strip()
                if polyline:
                    polylines.append(polyline)
        return steps, ";".join(polylines)


def get_map_provider() -> MapProvider:
    if settings.PROVIDER_MODE == "mock":
        return MockMapProvider()
    if settings.MAP_PROVIDER == "amap":
        if not settings.AMAP_WEB_KEY:
            raise ProviderUnavailable("高德 Web 服务 key 未配置", provider="amap")
        return AmapMapProvider()
    raise ProviderUnavailable("真实高德 Map Provider 尚未配置", provider="map")
