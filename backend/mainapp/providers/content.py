from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import quote

from django.conf import settings

from .base import ContentRecord, ProviderUnavailable


class ContentProvider(Protocol):
    name: str

    def search(
        self,
        item_type: str,
        item_id: str,
        query: str = "",
        *,
        limit: int = 5,
    ) -> list[ContentRecord]:
        ...


class MockContentProvider:
    name = "mock"

    def search(
        self,
        item_type: str,
        item_id: str,
        query: str = "",
        *,
        limit: int = 5,
    ) -> list[ContentRecord]:
        if item_type != "restaurant":
            return []
        keyword = query.strip() or item_id
        encoded = quote(keyword)
        now = datetime(2026, 12, 1, tzinfo=UTC)
        return [
            ContentRecord(
                platform="bilibili",
                title=f"{keyword} 探店体验",
                summary="演示内容元数据，点击跳转 B 站搜索页观看原视频。",
                cover_url=None,
                url=f"https://www.bilibili.com/search?keyword={encoded}",
                fetched_at=now,
            ),
            ContentRecord(
                platform="bilibili",
                title=f"{keyword} 四人聚餐怎么点",
                summary="演示内容元数据，不存储视频正文。",
                cover_url=None,
                url=f"https://www.bilibili.com/search?keyword={encoded}%20四人聚餐",
                fetched_at=now,
            ),
        ][:limit]


def get_content_provider() -> ContentProvider:
    if settings.PROVIDER_MODE == "mock" or settings.CONTENT_PROVIDER == "mock":
        return MockContentProvider()
    raise ProviderUnavailable("真实 Content Provider 尚未配置", provider="content")
