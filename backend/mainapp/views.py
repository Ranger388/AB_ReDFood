import json

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import connection
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    permission_classes,
    renderer_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response

from .exceptions import ApiError, request_id_for
from .models import (
    ContentLink,
    HealthConstraint,
    Interaction,
    Recipe,
    RecommendationSession,
    Restaurant,
    RestaurantState,
    RestaurantVisitRecord,
)
from .providers import ProviderError, get_content_provider, provider_summary
from .serializers import (
    ConstraintCreateSerializer,
    ConstraintUpdateSerializer,
    FeedbackSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RecommendRequestSerializer,
    RefreshSerializer,
    RegisterSerializer,
    RestaurantStatusSerializer,
    RouteRequestSerializer,
)
from .services.auth import (
    TokenError,
    decode_token,
    issue_tokens,
)
from .services.explanation import recipe_reason, restaurant_reason
from .services.feedback import submit_feedback
from .services.geo import plan_route, search_pois
from .services.payloads import (
    constraint_payload,
    content_link_payload,
    iso_datetime,
    profile_payload,
    recipe_payload,
    restaurant_payload,
    session_summary,
)
from .services.profile import ensure_profile
from .services.recommendation import run_recommendation
from .services.rules import active_constraints


def _sync_health_goals(profile) -> None:
    codes = list(
        HealthConstraint.objects.filter(
            user=profile.user,
            active=True,
            type="goal",
        ).values_list("code", flat=True)
    )
    profile.health_goals = codes
    profile.save(update_fields=["health_goals", "updated_at"])


@api_view(["GET"])
@permission_classes([AllowAny])
def healthz(request):
    try:
        connection.ensure_connection()
        database = "ok"
    except Exception:
        database = "unavailable"
    return Response(
        {
            "status": "ok" if database == "ok" else "degraded",
            "version": settings.APP_VERSION,
            "time": timezone.now().isoformat().replace("+00:00", "Z"),
            "database": database,
            "providers": provider_summary(),
        },
        status=200 if database == "ok" else 503,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    user_model = get_user_model()
    if user_model.objects.filter(username=data["username"]).exists():
        raise ApiError("CONFLICT", "用户名已存在", status_code=409)
    if data.get("email") and user_model.objects.filter(email=data["email"]).exists():
        raise ApiError("CONFLICT", "邮箱已存在", status_code=409)

    user = user_model.objects.create_user(
        username=data["username"],
        email=data.get("email", ""),
        password=data["password"],
        first_name=data.get("nickname", ""),
    )
    profile = ensure_profile(user)
    if data.get("nickname"):
        profile.nickname = data["nickname"]
        profile.save(update_fields=["nickname", "updated_at"])

    return Response(
        {
            "user": {
                "id": str(user.pk),
                "username": user.username,
                "email": user.email,
                "nickname": profile.nickname,
            },
            **issue_tokens(user),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = authenticate(
        request,
        username=serializer.validated_data["username"],
        password=serializer.validated_data["password"],
    )
    if user is None:
        raise ApiError("AUTH_REQUIRED", "用户名或密码错误", status_code=401)
    profile = ensure_profile(user)
    return Response(
        {
            "user": {
                "id": str(user.pk),
                "username": user.username,
                "email": user.email,
                "nickname": profile.nickname,
            },
            **issue_tokens(user),
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def refresh(request):
    serializer = RefreshSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        payload = decode_token(serializer.validated_data["refresh_token"], "refresh")
        user = get_user_model().objects.get(pk=payload["sub"])
    except (TokenError, get_user_model().DoesNotExist):
        raise ApiError("AUTH_REQUIRED", "refresh_token 无效", status_code=401)
    access = issue_tokens(user)["access_token"]
    return Response(
        {
            "access_token": access,
            "expires_in": settings.JWT_ACCESS_TTL_SECONDS,
        }
    )


@api_view(["GET", "PATCH"])
def profile(request):
    profile_obj = ensure_profile(request.user)
    if request.method == "GET":
        return Response(
            profile_payload(profile_obj, active_constraints(request.user))
        )

    serializer = ProfileUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    location = data.pop("location", None)
    if location:
        profile_obj.lat = location.get("lat", profile_obj.lat)
        profile_obj.lng = location.get("lng", profile_obj.lng)
        profile_obj.coord_system = location.get(
            "coord_system",
            profile_obj.coord_system,
        )

    for field in [
        "nickname",
        "city",
        "budget_per_person",
        "spice_level",
        "cuisines",
        "cooking_skill",
        "household_size",
        "default_radius_m",
        "health_goals",
    ]:
        if field in data:
            setattr(profile_obj, field, data[field])

    if "budget_per_person" in data and "budget_level" not in data:
        budget = data["budget_per_person"] or 0
        profile_obj.budget_level = (
            "low" if budget < 60 else "high" if budget >= 120 else "medium"
        )
    elif "budget_level" in data:
        profile_obj.budget_level = data["budget_level"]

    profile_obj.save()
    return Response(profile_payload(profile_obj, active_constraints(request.user)))


@api_view(["GET", "POST"])
def constraints(request):
    if request.method == "GET":
        items = [
            constraint_payload(item)
            for item in HealthConstraint.objects.filter(user=request.user)
        ]
        return Response({"items": items})

    serializer = ConstraintCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    if HealthConstraint.objects.filter(
        user=request.user,
        code=data["code"],
    ).exists():
        raise ApiError("CONFLICT", "该健康约束已存在", status_code=409)
    item = HealthConstraint.objects.create(user=request.user, **data)
    _sync_health_goals(ensure_profile(request.user))
    return Response(
        constraint_payload(item),
        status=status.HTTP_201_CREATED,
    )


@api_view(["PATCH", "DELETE"])
def constraint_detail(request, constraint_id: int):
    item = HealthConstraint.objects.filter(
        pk=constraint_id,
        user=request.user,
    ).first()
    if item is None:
        raise ApiError("NOT_FOUND", "健康约束不存在", status_code=404)

    if request.method == "DELETE":
        item.delete()
        _sync_health_goals(ensure_profile(request.user))
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = ConstraintUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    for field, value in serializer.validated_data.items():
        setattr(item, field, value)
    item.save()
    _sync_health_goals(ensure_profile(request.user))
    return Response(constraint_payload(item))


@api_view(["POST"])
def recommend(request):
    serializer = RecommendRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    outcome = run_recommendation(
        request.user,
        serializer.validated_data,
        request_id=request_id_for(request),
    )
    return Response(outcome["result"])


def _sse_event(event: str, data: dict) -> str:
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event}\ndata: {encoded}\n\n"


class ServerSentEventRenderer(BaseRenderer):
    media_type = "text/event-stream"
    format = "event-stream"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


@api_view(["POST"])
@renderer_classes([ServerSentEventRenderer, JSONRenderer])
def chat_stream(request):
    serializer = RecommendRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    payload = serializer.validated_data
    request_id = request_id_for(request)
    outcome = run_recommendation(request.user, payload, request_id=request_id)
    session = outcome["session"]
    result = outcome["result"]

    def stream():
        try:
            yield _sse_event(
                "session",
                {
                    "session_id": str(session.id),
                    "request_id": request_id,
                    "conversation_id": session.conversation.session_key,
                },
            )
            for event in outcome["trace"]:
                yield _sse_event(
                    "agent_status",
                    {
                        "agent": event["agent"],
                        "label": event["label"],
                        "status": "running",
                        "detail": f"正在执行{event['label']}",
                        "duration_ms": None,
                    },
                )
                yield _sse_event("agent_status", event)
            yield _sse_event(
                "intent",
                {
                    "intent": result["intent"],
                    "confidence": result["confidence"],
                    "decision_summary": result["decision_summary"],
                },
            )
            decision = result["decision_summary"]
            for index in range(0, len(decision), 12):
                yield _sse_event(
                    "token",
                    {"text": decision[index : index + 12]},
                )
            yield _sse_event("result", result)
            yield _sse_event(
                "done",
                {
                    "session_id": str(session.id),
                    "request_id": request_id,
                    "status": "partial" if result["degraded"] else "completed",
                    "timings": result["timings"],
                },
            )
        except Exception:
            yield _sse_event(
                "error",
                {
                    "code": "INTERNAL_ERROR",
                    "message": "流式响应中断",
                    "detail": {},
                    "recoverable": False,
                    "request_id": request_id,
                },
            )
            yield _sse_event(
                "done",
                {
                    "session_id": str(session.id),
                    "request_id": request_id,
                    "status": "failed",
                    "timings": {},
                },
            )

    response = StreamingHttpResponse(
        stream(),
        content_type="text/event-stream",
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


def _page_params(request) -> tuple[int, int]:
    try:
        page = max(1, int(request.query_params.get("page", 1)))
        page_size = min(100, max(1, int(request.query_params.get("page_size", 20))))
    except ValueError as exc:
        raise ApiError("VALIDATION_ERROR", "分页参数不合法", status_code=400) from exc
    return page, page_size


@api_view(["GET"])
def sessions(request):
    qs = RecommendationSession.objects.filter(user=request.user)
    intent = request.query_params.get("intent")
    if intent:
        qs = qs.filter(intent=intent)
    degraded = request.query_params.get("degraded")
    if degraded is not None:
        qs = qs.filter(degraded=degraded.lower() == "true")
    query = request.query_params.get("q")
    if query:
        qs = qs.filter(query__icontains=query)
    from_value = request.query_params.get("from")
    if from_value:
        qs = qs.filter(created_at__gte=from_value)
    to_value = request.query_params.get("to")
    if to_value:
        qs = qs.filter(created_at__lte=to_value)

    page, page_size = _page_params(request)
    total = qs.count()
    start = (page - 1) * page_size
    items = [
        session_summary(item)
        for item in qs[start : start + page_size]
    ]
    return Response(
        {
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_next": start + page_size < total,
        }
    )


@api_view(["GET"])
def session_detail(request, session_id):
    item = RecommendationSession.objects.filter(
        pk=session_id,
        user=request.user,
    ).first()
    if item is None:
        raise ApiError("NOT_FOUND", "会话不存在", status_code=404)
    messages = [
        {
            "id": f"msg_{message.pk}",
            "role": message.role,
            "content": message.content,
            "created_at": iso_datetime(message.created_at),
        }
        for message in item.conversation.messages.all()
    ]
    feedback = [
        {
            "id": f"int_{interaction.pk}",
            "item_type": interaction.item_type,
            "item_id": interaction.item_id,
            "action": interaction.action,
            "rating": interaction.rating,
            "created_at": iso_datetime(interaction.created_at),
        }
        for interaction in item.interactions.all()
    ]
    return Response(
        {
            "session": session_summary(item),
            "messages": messages,
            "result": item.result_snapshot,
            "feedback": feedback,
            "snapshot_version": "v1",
        }
    )


@api_view(["POST"])
def feedback(request):
    serializer = FeedbackSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response(submit_feedback(request.user, serializer.validated_data))


@api_view(["GET"])
def recipe_detail(request, recipe_id: int):
    recipe = Recipe.objects.prefetch_related(
        "recipe_ingredients__ingredient__allergens"
    ).select_related("nutrition").filter(pk=recipe_id).first()
    if recipe is None:
        raise ApiError("NOT_FOUND", "食谱不存在", status_code=404)
    constraints = list(active_constraints(request.user))
    profile_obj = ensure_profile(request.user)
    breakdown = {
        "semantic": 0.0,
        "profile_match": 0.0,
        "health_fit": 1.0,
        "time_fit": 1.0,
        "quality": round(recipe.quality_score, 4),
    }
    return Response(
        {
            "item": recipe_payload(
                recipe,
                score=round(recipe.quality_score, 4),
                breakdown=breakdown,
                reason=recipe_reason(recipe, profile_obj, constraints),
                constraints=constraints,
            )
        }
    )


def _restaurant_content_links(restaurant: Restaurant) -> list[dict]:
    saved = list(
        ContentLink.objects.filter(
            item_type="restaurant",
            item_id=f"rest-{restaurant.pk}",
        )
    )
    if saved:
        return [
            {
                "platform": item.platform,
                "title": item.title,
                "summary": item.summary,
                "cover_url": item.cover_url,
                "url": item.url,
                "fetched_at": iso_datetime(item.fetched_at),
            }
            for item in saved
        ]
    try:
        records = get_content_provider().search(
            "restaurant",
            f"rest-{restaurant.pk}",
            f"{restaurant.name} {restaurant.category}",
        )
    except ProviderError:
        return []
    for record in records:
        ContentLink.objects.create(
            item_type="restaurant",
            item_id=f"rest-{restaurant.pk}",
            platform=record.platform,
            title=record.title,
            summary=record.summary,
            cover_url=record.cover_url,
            url=record.url,
            fetched_at=record.fetched_at,
        )
    return [content_link_payload(record) for record in records]


@api_view(["GET"])
def restaurant_detail(request, restaurant_id: int):
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None:
        raise ApiError("NOT_FOUND", "餐馆不存在", status_code=404)
    profile_obj = ensure_profile(request.user)
    from mainapp.providers import GeoPoint, haversine_m

    distance = haversine_m(
        GeoPoint(profile_obj.lat or 30.2084, profile_obj.lng or 120.2115),
        GeoPoint(restaurant.lat, restaurant.lng),
    )
    content_links = _restaurant_content_links(restaurant)
    visits = [
        {
            "id": f"visit_{item.pk}",
            "restaurant_id": f"rest-{restaurant.pk}",
            "status": item.status,
            "visited_at": iso_datetime(item.visited_at),
            "note": item.note,
        }
        for item in RestaurantVisitRecord.objects.filter(
            user=request.user,
            restaurant=restaurant,
        )
    ]
    return Response(
        {
            "item": restaurant_payload(
                restaurant,
                distance_m=distance,
                score=round((restaurant.rating or 3.5) / 5.0, 4),
                breakdown={
                    "semantic": 0.0,
                    "profile_match": 0.0,
                    "quality": round((restaurant.rating or 3.5) / 5.0, 4),
                    "proximity": 0.0,
                    "context_fit": 0.0,
                    "freshness": 0.0,
                },
                reason=restaurant_reason(
                    restaurant,
                    distance,
                    float(profile_obj.budget_per_person)
                    if profile_obj.budget_per_person
                    else None,
                ),
                content_links=[],
            ),
            "content_links": content_links,
            "visit_records": visits,
        }
    )


@api_view(["GET"])
def content_links(request):
    item_type = request.query_params.get("item_type")
    item_id = request.query_params.get("item_id")
    if item_type not in {"recipe", "restaurant"} or not item_id:
        raise ApiError(
            "VALIDATION_ERROR",
            "item_type 和 item_id 必填",
            status_code=400,
        )
    saved = list(
        ContentLink.objects.filter(item_type=item_type, item_id=item_id)
    )
    if not saved:
        try:
            records = get_content_provider().search(item_type, item_id, item_id)
        except ProviderError:
            records = []
        for record in records:
            ContentLink.objects.create(
                item_type=item_type,
                item_id=item_id,
                platform=record.platform,
                title=record.title,
                summary=record.summary,
                cover_url=record.cover_url,
                url=record.url,
                fetched_at=record.fetched_at,
            )
        saved = list(
            ContentLink.objects.filter(item_type=item_type, item_id=item_id)
        )
    return Response(
        {
            "items": [
                {
                    "platform": item.platform,
                    "title": item.title,
                    "summary": item.summary,
                    "cover_url": item.cover_url,
                    "url": item.url,
                    "fetched_at": iso_datetime(item.fetched_at),
                }
                for item in saved
            ]
        }
    )


def _as_bool(value: str | None) -> bool:
    return str(value).lower() in {"1", "true", "yes"}


@api_view(["GET"])
def geo_poi(request):
    try:
        lat = float(request.query_params["lat"]) if request.query_params.get("lat") else None
        lng = float(request.query_params["lng"]) if request.query_params.get("lng") else None
        radius_m = int(request.query_params.get("radius_m", 3000))
        page, page_size = _page_params(request)
    except ValueError as exc:
        raise ApiError("VALIDATION_ERROR", "位置参数不合法", status_code=400) from exc

    return Response(
        search_pois(
            request.user,
            lat=lat,
            lng=lng,
            radius_m=radius_m,
            keyword=request.query_params.get("keyword", ""),
            category=request.query_params.get("category"),
            open_now=_as_bool(request.query_params.get("open_now")),
            page=page,
            page_size=page_size,
        )
    )


@api_view(["POST"])
def geo_route(request):
    serializer = RouteRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response(plan_route(request.user, serializer.validated_data))


@api_view(["GET"])
def metrics_summary(request):
    sessions_qs = RecommendationSession.objects.filter(user=request.user)
    count = sessions_qs.count()
    avg_latency = (
        int(sum(sessions_qs.values_list("latency_ms", flat=True)) / count)
        if count
        else 0
    )
    degraded = sessions_qs.filter(degraded=True).count()
    feedback_qs = Interaction.objects.filter(user=request.user)
    feedback_total = feedback_qs.count()
    save_total = feedback_qs.filter(action="save").count()
    return Response(
        {
            "sessions_total": count,
            "recommendations_total": count,
            "avg_latency_ms": avg_latency,
            "degraded_rate": round(degraded / count, 4) if count else 0.0,
            "feedback_total": feedback_total,
            "save_rate": round(save_total / feedback_total, 4)
            if feedback_total
            else 0.0,
        }
    )


@api_view(["GET"])
def restaurant_visit_records(request, restaurant_id: int):
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None:
        raise ApiError("NOT_FOUND", "餐馆不存在", status_code=404)
    items = [
        {
            "id": f"visit_{item.pk}",
            "restaurant_id": f"rest-{restaurant.pk}",
            "status": item.status,
            "visited_at": iso_datetime(item.visited_at),
            "note": item.note,
        }
        for item in RestaurantVisitRecord.objects.filter(
            user=request.user,
            restaurant=restaurant,
        )
    ]
    return Response({"items": items})


@api_view(["PUT"])
def restaurant_status(request, restaurant_id: int):
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None:
        raise ApiError("NOT_FOUND", "餐馆不存在", status_code=404)
    serializer = RestaurantStatusSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    state, _ = RestaurantState.objects.get_or_create(
        user=request.user,
        restaurant=restaurant,
    )
    state.visit_status = serializer.validated_data["status"]
    state.save(update_fields=["visit_status", "updated_at"])
    return Response(
        {
            "restaurant_id": f"rest-{restaurant.pk}",
            "status": state.visit_status,
            "updated_at": iso_datetime(state.updated_at),
        }
    )
