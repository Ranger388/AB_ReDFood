from datetime import UTC, datetime, timedelta
from urllib.parse import quote

from mainapp.models import RestaurantVisitRecord

VISIT_BLOGGERS = [
    {
        "name": "阿岚吃杭州",
        "rating": 5,
        "review": "招牌菜稳定，分量适合两个人，晚市排队约二十分钟。",
        "duration_s": 486,
    },
    {
        "name": "小满探店",
        "rating": 4,
        "review": "环境安静，靠窗位置适合聊天，人均比菜单预估略高。",
        "duration_s": 612,
    },
    {
        "name": "滨江饭搭子",
        "rating": 4,
        "review": "工作日午市性价比高，上菜快，辣度可以调整。",
        "duration_s": 358,
    },
    {
        "name": "一口江南",
        "rating": 5,
        "review": "食材新鲜，口味偏清爽，四个人点三菜一汤刚好。",
        "duration_s": 744,
    },
    {
        "name": "晚风食堂",
        "rating": 3,
        "review": "出品稳定但惊喜不多，适合附近办公的人解决晚饭。",
        "duration_s": 421,
    },
]


def ensure_visit_records(restaurant, *, count: int = 2) -> int:
    if restaurant.visit_records.exists():
        return 0
    created = 0
    for slot in range(count):
        blogger = VISIT_BLOGGERS[
            (restaurant.pk + slot) % len(VISIT_BLOGGERS)
        ]
        visited_at = datetime(2026, 11, 1, 12, 0, tzinfo=UTC) + timedelta(
            days=restaurant.pk % 25,
            hours=slot * 4,
        )
        keyword = quote(f"{restaurant.name} 探店")
        RestaurantVisitRecord.objects.update_or_create(
            restaurant=restaurant,
            blogger_name=blogger["name"],
            visited_at=visited_at,
            defaults={
                "status": "visited",
                "rating": blogger["rating"],
                "review": f"{restaurant.name}：{blogger['review']}",
                "video": {
                    "platform": "bilibili",
                    "title": f"{restaurant.name} 探店｜{blogger['name']}",
                    "url": f"https://search.bilibili.com/all?keyword={keyword}",
                    "cover_url": None,
                    "published_at": f"2026-11-{restaurant.pk % 25 + 1:02d}T12:00:00Z",
                    "duration_s": blogger["duration_s"] + slot * 30,
                },
            },
        )
        created += 1
    return created
