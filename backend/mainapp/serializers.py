from rest_framework import serializers


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(min_length=8, max_length=128, write_only=True)
    nickname = serializers.CharField(max_length=80, required=False, allow_blank=True)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, write_only=True)


class RefreshSerializer(serializers.Serializer):
    refresh_token = serializers.CharField()


class ProfileUpdateSerializer(serializers.Serializer):
    nickname = serializers.CharField(max_length=80, required=False, allow_blank=True)
    city = serializers.CharField(max_length=80, required=False)
    location = serializers.DictField(required=False)
    budget_per_person = serializers.FloatField(
        min_value=0,
        required=False,
        allow_null=True,
    )
    budget_level = serializers.ChoiceField(
        choices=["low", "medium", "high"],
        required=False,
    )
    spice_level = serializers.ChoiceField(
        choices=["none", "mild", "medium", "hot"],
        required=False,
    )
    cuisines = serializers.ListField(
        child=serializers.CharField(max_length=40),
        required=False,
    )
    cooking_skill = serializers.ChoiceField(
        choices=["beginner", "intermediate", "advanced"],
        required=False,
    )
    household_size = serializers.IntegerField(min_value=1, max_value=20, required=False)
    default_radius_m = serializers.IntegerField(
        min_value=100,
        max_value=50000,
        required=False,
    )
    health_goals = serializers.ListField(
        child=serializers.CharField(max_length=80),
        required=False,
    )


class ConstraintCreateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=80)
    name = serializers.CharField(max_length=120)
    type = serializers.ChoiceField(
        choices=["allergy", "condition", "goal", "avoidance"]
    )
    severity = serializers.ChoiceField(choices=["hard", "soft", "goal"])
    active = serializers.BooleanField(default=True)
    note = serializers.CharField(max_length=240, required=False, allow_blank=True)


class ConstraintUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    active = serializers.BooleanField(required=False)
    note = serializers.CharField(max_length=240, required=False, allow_blank=True)


class GeoPointSerializer(serializers.Serializer):
    lat = serializers.FloatField()
    lng = serializers.FloatField()
    coord_system = serializers.CharField(default="gcj02")
    source = serializers.CharField(default="browser")
    accuracy_m = serializers.FloatField(required=False, allow_null=True)


class RecommendOptionsSerializer(serializers.Serializer):
    max_recipes = serializers.IntegerField(min_value=0, max_value=10, default=5)
    max_restaurants = serializers.IntegerField(min_value=0, max_value=10, default=5)
    radius_m = serializers.IntegerField(min_value=100, max_value=50000, default=3000)
    include_content = serializers.BooleanField(default=True)
    force_refresh = serializers.BooleanField(default=False)


class RecommendRequestSerializer(serializers.Serializer):
    query = serializers.CharField(min_length=1, max_length=2000)
    conversation_id = serializers.CharField(
        max_length=80,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    client_request_id = serializers.CharField(
        max_length=120,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    location = GeoPointSerializer(required=False, allow_null=True)
    client_context = serializers.DictField(required=False)
    options = RecommendOptionsSerializer(required=False)


class FeedbackSerializer(serializers.Serializer):
    idempotency_key = serializers.CharField(
        max_length=120,
        required=False,
        allow_blank=True,
    )
    session_id = serializers.CharField(max_length=80, required=False, allow_null=True)
    item_type = serializers.ChoiceField(choices=["recipe", "restaurant"])
    item_id = serializers.CharField(max_length=80)
    action = serializers.ChoiceField(
        choices=["click", "save", "unsave", "reject", "unreject", "rate"]
    )
    rating = serializers.IntegerField(
        min_value=1,
        max_value=5,
        required=False,
        allow_null=True,
    )
    reason = serializers.CharField(max_length=240, required=False, allow_blank=True)
    context = serializers.DictField(required=False)

    def validate(self, attrs):
        if attrs["action"] == "rate" and attrs.get("rating") is None:
            raise serializers.ValidationError({"rating": ["rate 动作必须提供评分"]})
        if attrs["action"] != "rate" and attrs.get("rating") is not None:
            raise serializers.ValidationError({"rating": ["只有 rate 动作可以传评分"]})
        return attrs


class RouteRequestSerializer(serializers.Serializer):
    class DestinationSerializer(serializers.Serializer):
        poi_id = serializers.CharField(required=False, allow_blank=True)
        location = GeoPointSerializer(required=False)
        lat = serializers.FloatField(required=False)
        lng = serializers.FloatField(required=False)
        coord_system = serializers.CharField(default="gcj02", required=False)
        source = serializers.CharField(default="poi", required=False)

        def validate(self, attrs):
            location = attrs.get("location") or attrs
            if location.get("lat") is None or location.get("lng") is None:
                raise serializers.ValidationError("目的地缺少 lat/lng")
            return attrs

    session_id = serializers.CharField(max_length=80, required=False, allow_null=True)
    origin = GeoPointSerializer()
    destination = DestinationSerializer()
    mode = serializers.ChoiceField(choices=["walking", "driving", "transit"])


class RestaurantStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=["want_to_go", "visited", "favorite", "none"]
    )
