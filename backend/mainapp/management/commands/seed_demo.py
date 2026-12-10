from datetime import UTC, datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from mainapp.models import (
    Allergen,
    Ingredient,
    IngredientAllergen,
    Recipe,
    RecipeIngredient,
    RecipeNutrition,
    Restaurant,
)
from mainapp.providers.embedding import MockEmbeddingProvider
from mainapp.providers.map import MOCK_POIS
from mainapp.services.profile import ensure_profile
from mainapp.services.visit_records import ensure_visit_records

ALLERGENS = {
    "peanut": "花生",
    "shellfish": "甲壳类",
    "milk": "牛奶",
    "egg": "鸡蛋",
    "wheat": "小麦",
    "soy": "大豆",
}

INGREDIENTS = {
    "嫩豆腐": ("豆制品", [], []),
    "鸡胸肉": ("肉类", ["鸡胸肉末"], []),
    "鸡腿": ("肉类", ["鸡腿肉"], []),
    "牛腩": ("肉类", ["牛肉"], []),
    "牛肉": ("肉类", [], []),
    "鲈鱼": ("水产", [], []),
    "虾仁": ("水产", ["虾"], ["shellfish"]),
    "花生米": ("坚果", ["花生", "花生碎"], ["peanut"]),
    "鸡蛋": ("蛋类", ["蛋液"], ["egg"]),
    "牛奶": ("乳制品", ["鲜奶"], ["milk"]),
    "面粉": ("主食", ["小麦粉"], ["wheat"]),
    "酱油": ("调味", ["生抽"], ["soy"]),
    "豆瓣酱": ("调味", ["郫县豆瓣"], ["soy"]),
    "番茄": ("蔬菜", ["西红柿"], []),
    "白玉菇": ("菌菇", ["蘑菇"], []),
    "香菇": ("菌菇", [], []),
    "西兰花": ("蔬菜", [], []),
    "香菜": ("蔬菜", ["芫荽"], []),
    "葱": ("蔬菜", ["小葱"], []),
    "姜": ("调味", ["生姜"], []),
    "蒜": ("调味", ["蒜末"], []),
    "花椒": ("调味", [], []),
    "干辣椒": ("调味", ["辣椒"], []),
    "蜂蜜": ("调味", [], []),
}


BASE_RECIPES = [
    {
        "title": "麻婆豆腐",
        "cuisine": "川菜",
        "ingredients": ["嫩豆腐", "鸡胸肉", "豆瓣酱", "花椒", "蒜"],
        "tags": ["川菜", "微辣", "高蛋白"],
        "nutrition": (286, 22.4, 12.6, 18.2, 4.1, 3.2, 620, 85),
    },
    {
        "title": "宫保鸡丁",
        "cuisine": "川菜",
        "ingredients": ["鸡胸肉", "花生米", "干辣椒", "葱", "酱油"],
        "tags": ["川菜", "微辣", "坚果"],
        "nutrition": (340, 25.0, 18.0, 20.0, 4.5, 5.0, 760, 95),
    },
    {
        "title": "番茄菌菇豆腐煲",
        "cuisine": "家常菜",
        "ingredients": ["番茄", "嫩豆腐", "白玉菇", "鸡蛋", "葱"],
        "tags": ["家常菜", "清淡", "高纤维"],
        "nutrition": (230, 16.0, 9.0, 22.0, 5.2, 6.0, 540, 60),
    },
    {
        "title": "清蒸鲈鱼",
        "cuisine": "江浙菜",
        "ingredients": ["鲈鱼", "姜", "葱", "酱油"],
        "tags": ["江浙菜", "清淡", "高蛋白"],
        "nutrition": (210, 26.0, 8.0, 3.0, 0.5, 1.0, 480, 90),
    },
    {
        "title": "白灼虾",
        "cuisine": "粤菜",
        "ingredients": ["虾仁", "姜", "葱"],
        "tags": ["粤菜", "清淡", "海鲜"],
        "nutrition": (160, 24.0, 3.0, 2.0, 0.2, 0.5, 420, 110),
    },
    {
        "title": "香菜牛肉",
        "cuisine": "湘菜",
        "ingredients": ["牛肉", "香菜", "干辣椒", "蒜"],
        "tags": ["湘菜", "中辣", "高蛋白"],
        "nutrition": (320, 28.0, 18.0, 8.0, 2.0, 2.0, 700, 120),
    },
    {
        "title": "牛奶炖蛋",
        "cuisine": "家常菜",
        "ingredients": ["牛奶", "鸡蛋"],
        "tags": ["家常菜", "清淡", "甜品"],
        "nutrition": (220, 12.0, 10.0, 18.0, 0.2, 16.0, 180, 40),
    },
    {
        "title": "葱油拌面",
        "cuisine": "江浙菜",
        "ingredients": ["面粉", "葱", "酱油"],
        "tags": ["江浙菜", "主食", "快手"],
        "nutrition": (420, 12.0, 15.0, 58.0, 2.5, 4.0, 900, 50),
    },
    {
        "title": "日式照烧鸡",
        "cuisine": "日料",
        "ingredients": ["鸡腿", "酱油", "蜂蜜", "姜"],
        "tags": ["日料", "咸鲜", "高蛋白"],
        "nutrition": (360, 28.0, 18.0, 16.0, 1.0, 10.0, 880, 100),
    },
    {
        "title": "番茄牛腩",
        "cuisine": "家常菜",
        "ingredients": ["牛腩", "番茄", "葱", "姜"],
        "tags": ["家常菜", "清淡", "炖菜"],
        "nutrition": (380, 27.0, 20.0, 18.0, 3.0, 7.0, 720, 130),
    },
    {
        "title": "蒜蓉西兰花",
        "cuisine": "家常菜",
        "ingredients": ["西兰花", "蒜"],
        "tags": ["家常菜", "清淡", "低脂"],
        "nutrition": (120, 6.0, 4.0, 14.0, 6.0, 4.0, 360, 30),
    },
    {
        "title": "香菇滑鸡",
        "cuisine": "粤菜",
        "ingredients": ["鸡腿", "香菇", "酱油", "姜"],
        "tags": ["粤菜", "清淡", "高蛋白"],
        "nutrition": (300, 26.0, 14.0, 12.0, 3.0, 3.0, 680, 95),
    },
]

VARIANTS = [
    ("少油版", 5, ["低脂"]),
    ("快手版", -8, ["快手"]),
    ("家常版", 0, ["家常"]),
    ("一锅版", 8, ["一锅出"]),
    ("轻负担版", 3, ["低脂", "轻负担"]),
]


class Command(BaseCommand):
    help = "Seed demo recipes, restaurants, allergens and a demo user."

    def handle(self, *args, **options):
        now = datetime(2026, 12, 8, tzinfo=UTC)
        allergen_objects = {
            code: Allergen.objects.update_or_create(
                code=code,
                defaults={"name": name},
            )[0]
            for code, name in ALLERGENS.items()
        }

        ingredient_objects = {}
        for name, (category, aliases, allergens) in INGREDIENTS.items():
            ingredient, _ = Ingredient.objects.update_or_create(
                name=name,
                defaults={
                    "category": category,
                    "aliases": aliases,
                },
            )
            ingredient_objects[name] = ingredient
            for code in allergens:
                IngredientAllergen.objects.get_or_create(
                    ingredient=ingredient,
                    allergen=allergen_objects[code],
                )

        embedder = MockEmbeddingProvider()
        recipe_count = 0
        for base_index, base in enumerate(BASE_RECIPES):
            for variant_index, (variant, time_delta, extra_tags) in enumerate(VARIANTS):
                title = f"{variant}{base['title']}"
                cook_time = max(10, 30 + base_index * 2 + time_delta)
                servings = 2 if variant_index % 2 == 0 else 4
                nutrition_values = base["nutrition"]
                factor = 1.0 + variant_index * 0.03
                embedding_text = " ".join(
                    [
                        title,
                        base["cuisine"],
                        *base["tags"],
                        *extra_tags,
                        *base["ingredients"],
                    ]
                )
                recipe, _ = Recipe.objects.update_or_create(
                    title=title,
                    defaults={
                        "summary": f"{base['cuisine']}家常做法，适合{variant}场景。",
                        "cuisine": base["cuisine"],
                        "difficulty": "easy" if variant_index < 3 else "medium",
                        "cook_time_min": cook_time,
                        "servings": servings,
                        "tags": list(dict.fromkeys([*base["tags"], *extra_tags])),
                        "steps": [
                            {
                                "order": 1,
                                "text": f"准备{ '、'.join(base['ingredients'][:3]) }。",
                                "duration_min": 5,
                            },
                            {
                                "order": 2,
                                "text": "按少油方式处理主食材，控制火候。",
                                "duration_min": 8,
                            },
                            {
                                "order": 3,
                                "text": "加入调味并翻炒或焖煮至熟。",
                                "duration_min": max(5, cook_time - 15),
                            },
                            {
                                "order": 4,
                                "text": "装盘，按个人口味调整咸淡。",
                                "duration_min": 2,
                            },
                        ],
                        "embedding": embedder.embed([embedding_text])[0],
                        "quality_score": round(0.72 + (base_index % 5) * 0.04, 4),
                        "is_demo": True,
                        "source_updated_at": now,
                    },
                )
                RecipeIngredient.objects.filter(recipe=recipe).delete()
                for ingredient_index, ingredient_name in enumerate(base["ingredients"]):
                    RecipeIngredient.objects.create(
                        recipe=recipe,
                        ingredient=ingredient_objects[ingredient_name],
                        amount=Decimal(str(80 + ingredient_index * 30)),
                        unit="g",
                    )
                RecipeNutrition.objects.update_or_create(
                    recipe=recipe,
                    defaults={
                        "kcal": round(nutrition_values[0] * factor, 1),
                        "protein_g": round(nutrition_values[1] * factor, 1),
                        "fat_g": round(nutrition_values[2] * factor, 1),
                        "carb_g": round(nutrition_values[3] * factor, 1),
                        "fiber_g": round(nutrition_values[4] * factor, 1),
                        "sugar_g": round(nutrition_values[5] * factor, 1),
                        "sodium_mg": round(nutrition_values[6] * factor, 1),
                        "purine_mg": round(nutrition_values[7] * factor, 1),
                    },
                )
                recipe_count += 1

        restaurant_count = 0
        visit_count = 0
        for poi in MOCK_POIS:
            cost = Decimal(str(poi.avg_cost or 0))
            price_level = "low" if cost < 60 else "high" if cost >= 120 else "medium"
            restaurant, _ = Restaurant.objects.update_or_create(
                amap_poi_id=poi.poi_id,
                defaults={
                    "name": poi.name,
                    "category": poi.category,
                    "address": poi.address,
                    "city": poi.city,
                    "lat": poi.lat,
                    "lng": poi.lng,
                    "phone": poi.phone,
                    "rating": poi.rating,
                    "avg_cost": cost,
                    "price_level": price_level,
                    "business_status": poi.business_status,
                    "business_hours": poi.business_hours,
                    "tags": poi.tags,
                    "last_synced_at": poi.updated_at,
                    "is_demo": True,
                },
            )
            visit_count += ensure_visit_records(restaurant)
            restaurant_count += 1

        user_model = get_user_model()
        demo_user, created = user_model.objects.get_or_create(
            username="demo",
            defaults={"first_name": "演示用户"},
        )
        if created:
            demo_user.set_unusable_password()
            demo_user.save(update_fields=["password"])
        ensure_profile(demo_user)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {recipe_count} recipes, {restaurant_count} restaurants, "
                f"{visit_count} visit records."
            )
        )
