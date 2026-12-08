import uuid

from django.core.exceptions import ValidationError
from django.db import transaction

from mainapp.exceptions import ApiError
from mainapp.models import (
    Interaction,
    RecommendationSession,
    Restaurant,
    RestaurantState,
)

from .payloads import iso_datetime


def _restaurant_from_item_id(item_id: str):
    if item_id.startswith("rest-"):
        try:
            return Restaurant.objects.filter(pk=int(item_id[5:])).first()
        except ValueError:
            return None
    return Restaurant.objects.filter(amap_poi_id=item_id).first()


def _same_request(interaction, data: dict, session) -> bool:
    return (
        interaction.item_type == data["item_type"]
        and interaction.item_id == data["item_id"]
        and interaction.action == data["action"]
        and interaction.rating == data.get("rating")
        and interaction.session_id == (session.id if session else None)
    )


def _payload(interaction, *, replay: bool) -> dict:
    return {
        "interaction_id": str(interaction.pk),
        "accepted": True,
        "idempotent_replay": replay,
        "created_at": iso_datetime(interaction.created_at),
    }


def _apply_restaurant_state(user, data: dict) -> None:
    if data["item_type"] != "restaurant":
        return
    restaurant = _restaurant_from_item_id(data["item_id"])
    if restaurant is None:
        return
    state, _ = RestaurantState.objects.get_or_create(
        user=user,
        restaurant=restaurant,
    )
    action = data["action"]
    if action == "save":
        state.saved = True
        state.rejected = False
    elif action == "unsave":
        state.saved = False
    elif action == "reject":
        state.rejected = True
        state.saved = False
    elif action == "unreject":
        state.rejected = False
    elif action == "rate":
        state.rating = data.get("rating")
    state.save()


def submit_feedback(user, data: dict) -> dict:
    idempotency_key = (
        data.get("idempotency_key") or f"fb_{uuid.uuid4().hex[:16]}"
    )
    session = None
    if data.get("session_id"):
        try:
            session = RecommendationSession.objects.filter(
                pk=data["session_id"],
                user=user,
            ).first()
        except (ValidationError, ValueError):
            session = None
        if session is None:
            raise ApiError(
                "NOT_FOUND",
                "推荐会话不存在",
                status_code=404,
            )

    existing = Interaction.objects.filter(
        user=user,
        idempotency_key=idempotency_key,
    ).first()
    if existing:
        if not _same_request(existing, data, session):
            raise ApiError(
                "IDEMPOTENCY_CONFLICT",
                "同一个幂等键对应了不同请求",
                status_code=409,
            )
        return _payload(existing, replay=True)

    with transaction.atomic():
        interaction, created = Interaction.objects.get_or_create(
            user=user,
            item_type=data["item_type"],
            item_id=data["item_id"],
            action=data["action"],
            defaults={
                "session": session,
                "idempotency_key": idempotency_key,
                "rating": data.get("rating"),
                "reason": data.get("reason", ""),
                "context": data.get("context", {}),
            },
        )
        if not created:
            if data["action"] == "rate":
                interaction.rating = data.get("rating")
                interaction.save(update_fields=["rating"])
            _apply_restaurant_state(user, data)
            return _payload(interaction, replay=True)

        _apply_restaurant_state(user, data)

    return _payload(interaction, replay=False)
