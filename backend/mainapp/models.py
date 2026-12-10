import uuid

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UserProfile(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_profile",
    )
    nickname = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80, default="杭州")
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    coord_system = models.CharField(max_length=16, default="gcj02")
    budget_per_person = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    budget_level = models.CharField(
        max_length=16,
        choices=[
            ("low", "低"),
            ("medium", "中"),
            ("high", "高"),
        ],
        default="medium",
    )
    spice_level = models.CharField(
        max_length=16,
        choices=[
            ("none", "不辣"),
            ("mild", "微辣"),
            ("medium", "中辣"),
            ("hot", "重辣"),
        ],
        default="mild",
    )
    cuisines = models.JSONField(default=list, blank=True)
    cooking_skill = models.CharField(
        max_length=16,
        choices=[
            ("beginner", "新手"),
            ("intermediate", "熟练"),
            ("advanced", "进阶"),
        ],
        default="intermediate",
    )
    household_size = models.PositiveSmallIntegerField(default=2)
    default_radius_m = models.PositiveIntegerField(default=3000)
    health_goals = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"{self.user.username} profile"


class HealthConstraint(TimeStampedModel):
    TYPE_CHOICES = [
        ("allergy", "过敏原"),
        ("condition", "疾病忌口"),
        ("goal", "健康目标"),
        ("avoidance", "主动忌口"),
    ]
    SEVERITY_CHOICES = [
        ("hard", "硬约束"),
        ("soft", "软约束"),
        ("goal", "目标约束"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_constraints",
    )
    code = models.CharField(max_length=80)
    name = models.CharField(max_length=120)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    active = models.BooleanField(default=True)
    source = models.CharField(max_length=32, default="user")
    note = models.CharField(max_length=240, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "code"],
                name="uniq_user_constraint_code",
            )
        ]
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user.username}:{self.code}"


class Allergen(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=80)

    def __str__(self):
        return self.name


class Ingredient(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    aliases = models.JSONField(default=list, blank=True)
    category = models.CharField(max_length=80, blank=True)
    purine_level = models.CharField(max_length=20, blank=True)
    glycemic_index = models.FloatField(null=True, blank=True)
    sodium_per_100g = models.FloatField(null=True, blank=True)
    allergens = models.ManyToManyField(
        Allergen,
        through="IngredientAllergen",
        related_name="ingredients",
        blank=True,
    )

    def __str__(self):
        return self.name


class IngredientAllergen(models.Model):
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE)
    allergen = models.ForeignKey(Allergen, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["ingredient", "allergen"],
                name="uniq_ingredient_allergen",
            )
        ]


class Recipe(TimeStampedModel):
    DIFFICULTY_CHOICES = [
        ("easy", "简单"),
        ("medium", "中等"),
        ("hard", "较难"),
    ]

    title = models.CharField(max_length=160)
    summary = models.TextField(blank=True)
    cuisine = models.CharField(max_length=40, blank=True)
    difficulty = models.CharField(
        max_length=16,
        choices=DIFFICULTY_CHOICES,
        default="easy",
    )
    cook_time_min = models.PositiveIntegerField(default=30)
    servings = models.PositiveSmallIntegerField(default=2)
    steps = models.JSONField(default=list, blank=True)
    image_url = models.URLField(max_length=500, null=True, blank=True)
    source_url = models.URLField(max_length=500, null=True, blank=True)
    tags = models.JSONField(default=list, blank=True)
    embedding = models.JSONField(default=list, blank=True)
    quality_score = models.FloatField(default=0.8)
    is_demo = models.BooleanField(default=False)
    source_updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-quality_score", "title"]

    def __str__(self):
        return self.title


class RecipeIngredient(models.Model):
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="recipe_ingredients",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="recipe_uses",
    )
    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    amount_text = models.CharField(max_length=40, blank=True)
    unit = models.CharField(max_length=20, blank=True)
    optional = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "ingredient"],
                name="uniq_recipe_ingredient",
            )
        ]


class RecipeNutrition(models.Model):
    recipe = models.OneToOneField(
        Recipe,
        on_delete=models.CASCADE,
        related_name="nutrition",
    )
    kcal = models.FloatField(null=True, blank=True)
    protein_g = models.FloatField(null=True, blank=True)
    fat_g = models.FloatField(null=True, blank=True)
    carb_g = models.FloatField(null=True, blank=True)
    fiber_g = models.FloatField(null=True, blank=True)
    sugar_g = models.FloatField(null=True, blank=True)
    sodium_mg = models.FloatField(null=True, blank=True)
    purine_mg = models.FloatField(null=True, blank=True)


class Restaurant(TimeStampedModel):
    amap_poi_id = models.CharField(max_length=80, unique=True)
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=240, blank=True)
    city = models.CharField(max_length=80, default="杭州")
    lat = models.FloatField()
    lng = models.FloatField()
    phone = models.CharField(max_length=40, blank=True)
    rating = models.FloatField(null=True, blank=True)
    avg_cost = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    price_level = models.CharField(
        max_length=16,
        choices=[
            ("low", "低"),
            ("medium", "中"),
            ("high", "高"),
        ],
        default="medium",
    )
    business_status = models.CharField(
        max_length=16,
        choices=[
            ("open", "营业中"),
            ("closed", "休息中"),
            ("unknown", "未知"),
        ],
        default="unknown",
    )
    business_hours = models.JSONField(default=list, blank=True)
    tags = models.JSONField(default=list, blank=True)
    image_url = models.URLField(max_length=500, null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        ordering = ["-rating", "name"]
        indexes = [
            models.Index(fields=["lat", "lng"]),
            models.Index(fields=["category"]),
        ]

    def __str__(self):
        return self.name


class PoiCache(models.Model):
    query_hash = models.CharField(max_length=64, unique=True)
    payload = models.JSONField(default=dict)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)


class Conversation(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_conversations",
    )
    session_key = models.CharField(max_length=80, unique=True)
    title = models.CharField(max_length=160, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "-updated_at"])]

    def __str__(self):
        return self.title or self.session_key


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    role = models.CharField(
        max_length=16,
        choices=[
            ("user", "用户"),
            ("assistant", "助手"),
        ],
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class RecommendationSession(models.Model):
    STATUS_CHOICES = [
        ("completed", "完成"),
        ("partial", "部分完成"),
        ("failed", "失败"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recommendation_sessions",
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="recommendation_sessions",
    )
    client_request_id = models.CharField(max_length=120, null=True, blank=True)
    request_fingerprint = models.CharField(max_length=64, blank=True)
    query = models.TextField()
    title = models.CharField(max_length=160, blank=True)
    intent = models.CharField(max_length=20, default="recipe")
    confidence = models.FloatField(default=0.0)
    result_count = models.PositiveIntegerField(default=0)
    degraded = models.BooleanField(default=False)
    latency_ms = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed")
    result_snapshot = models.JSONField(default=dict)
    profile_snapshot = models.JSONField(default=dict)
    constraint_snapshot = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["user", "client_request_id", "-created_at"]),
        ]

    def __str__(self):
        return self.title or str(self.id)


class RecommendationItem(models.Model):
    session = models.ForeignKey(
        RecommendationSession,
        on_delete=models.CASCADE,
        related_name="items",
    )
    rank = models.PositiveIntegerField()
    item_type = models.CharField(max_length=20)
    item_id = models.CharField(max_length=80)
    score = models.FloatField(default=0.0)
    score_breakdown = models.JSONField(default=dict)
    reasons = models.JSONField(default=list, blank=True)
    evidence = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["rank"]


class Interaction(models.Model):
    ACTION_CHOICES = [
        ("click", "点击"),
        ("save", "收藏"),
        ("unsave", "取消收藏"),
        ("reject", "否决"),
        ("unreject", "取消否决"),
        ("rate", "评分"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_interactions",
    )
    session = models.ForeignKey(
        RecommendationSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="interactions",
    )
    idempotency_key = models.CharField(max_length=120)
    item_type = models.CharField(max_length=20)
    item_id = models.CharField(max_length=80)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    reason = models.CharField(max_length=240, blank=True)
    context = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                name="uniq_user_feedback_idempotency",
            ),
            models.UniqueConstraint(
                fields=["user", "item_type", "item_id", "action"],
                name="uniq_user_feedback_action",
            ),
        ]
        indexes = [models.Index(fields=["user", "item_type", "item_id"])]


class RestaurantState(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="restaurant_states",
    )
    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.CASCADE,
        related_name="user_states",
    )
    saved = models.BooleanField(default=False)
    rejected = models.BooleanField(default=False)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    visit_status = models.CharField(
        max_length=20,
        choices=[
            ("none", "无"),
            ("want_to_go", "想去"),
            ("visited", "已去"),
            ("favorite", "常去"),
        ],
        default="none",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "restaurant"],
                name="uniq_user_restaurant_state",
            )
        ]


class ContentLink(models.Model):
    item_type = models.CharField(max_length=20)
    item_id = models.CharField(max_length=80)
    platform = models.CharField(max_length=32)
    title = models.CharField(max_length=200)
    summary = models.TextField(blank=True)
    cover_url = models.URLField(max_length=500, null=True, blank=True)
    url = models.URLField(max_length=500)
    fetched_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["item_type", "item_id"])]


class RoutePlan(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="route_plans",
    )
    session = models.ForeignKey(
        RecommendationSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="route_plans",
    )
    mode = models.CharField(
        max_length=16,
        choices=[
            ("walking", "步行"),
            ("driving", "驾车"),
            ("transit", "公交"),
        ],
    )
    origin = models.JSONField(default=dict)
    destination = models.JSONField(default=dict)
    distance_m = models.PositiveIntegerField(null=True, blank=True)
    duration_s = models.PositiveIntegerField(null=True, blank=True)
    polyline = models.TextField(blank=True)
    steps = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=32, default="mock")
    degraded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class RestaurantVisitRecord(models.Model):
    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.CASCADE,
        related_name="visit_records",
    )
    status = models.CharField(max_length=20, default="visited")
    blogger_name = models.CharField(max_length=80, blank=True)
    visited_at = models.DateTimeField(null=True, blank=True)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    review = models.TextField(blank=True)
    video = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-visited_at", "-id"]
