from dataclasses import dataclass, field
from datetime import datetime


class ProviderError(Exception):
    code = "PROVIDER_ERROR"
    provider = "unknown"

    def __init__(self, message: str, *, provider: str | None = None):
        super().__init__(message)
        self.message = message
        if provider:
            self.provider = provider


class ProviderTimeout(ProviderError):
    code = "PROVIDER_TIMEOUT"


class ProviderUnavailable(ProviderError):
    code = "PROVIDER_UNAVAILABLE"


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lng: float
    coord_system: str = "gcj02"
    source: str = "browser"


@dataclass(frozen=True)
class PoiRecord:
    poi_id: str
    name: str
    category: str
    address: str
    city: str
    lat: float
    lng: float
    rating: float | None
    avg_cost: float | None
    business_status: str
    phone: str = ""
    business_hours: list[dict] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    image_url: str | None = None
    source: str = "mock"
    updated_at: datetime | None = None


@dataclass(frozen=True)
class ContentRecord:
    platform: str
    title: str
    summary: str
    cover_url: str | None
    url: str
    fetched_at: datetime | None = None


@dataclass(frozen=True)
class RouteRecord:
    mode: str
    distance_m: int
    duration_s: int
    polyline: str
    steps: list[dict]
    source: str = "mock"
