from datetime import timedelta

from django.utils import timezone

from mainapp.models import Interaction, Recipe, Restaurant, RestaurantState

EMPTY_SIGNALS = {
    "direct": {},
    "liked_cuisines": set(),
    "liked_tags": set(),
    "disliked_cuisines": set(),
    "disliked_tags": set(),
}


def _item_pk(item_id: str, prefix: str) -> int | None:
    if not item_id.startswith(prefix):
        return None
    try:
        return int(item_id[len(prefix) :])
    except ValueError:
        return None


def _signal_state(interactions) -> dict[str, dict]:
    state: dict[str, dict] = {}
    for interaction in interactions:
        entry = state.setdefault(
            interaction.item_id,
            {"saved": False, "rejected": False, "rating": None},
        )
        if interaction.action in {"save", "unsave"} and "save_seen" not in entry:
            entry["save_seen"] = True
            entry["saved"] = interaction.action == "save"
        elif interaction.action in {"reject", "unreject"} and "reject_seen" not in entry:
            entry["reject_seen"] = True
            entry["rejected"] = interaction.action == "reject"
        elif interaction.action == "rate" and entry["rating"] is None:
            entry["rating"] = interaction.rating
    return state


def feedback_signals(user, item_type: str, *, days: int = 30) -> dict:
    """Build item-type-scoped feedback signals.

    Recipe signals never read restaurant feedback or restaurant state, and vice
    versa. This keeps "want to go" from leaking into recipe ranking.
    """
    if item_type not in {"recipe", "restaurant"}:
        raise ValueError("unsupported item_type")

    since = timezone.now() - timedelta(days=days)
    interactions = list(
        Interaction.objects.filter(
            user=user,
            item_type=item_type,
            created_at__gte=since,
        ).order_by("-created_at")[:400]
    )
    state = _signal_state(interactions)
    if not state:
        return {key: value.copy() for key, value in EMPTY_SIGNALS.items()}

    prefix = "recipe-" if item_type == "recipe" else "rest-"
    ids = [
        pk
        for item_id in state
        if (pk := _item_pk(item_id, prefix)) is not None
    ]
    model = Recipe if item_type == "recipe" else Restaurant
    records = {record.pk: record for record in model.objects.filter(pk__in=ids)}

    direct: dict[str, float] = {}
    liked_cuisines: set[str] = set()
    liked_tags: set[str] = set()
    disliked_cuisines: set[str] = set()
    disliked_tags: set[str] = set()

    for item_id, entry in state.items():
        delta = 0.0
        positive = entry["saved"] or (entry["rating"] or 0) >= 4
        negative = entry["rejected"] or 0 < (entry["rating"] or 0) <= 2
        if entry["saved"]:
            delta += 0.08
        if entry["rejected"]:
            delta -= 0.16
        if entry["rating"] is not None:
            delta += (entry["rating"] - 3) * 0.02
        direct[item_id] = round(delta, 4)

        pk = _item_pk(item_id, prefix)
        record = records.get(pk) if pk is not None else None
        if record is None:
            continue
        if item_type == "recipe":
            cuisine = record.cuisine
            tags = set(record.tags)
        else:
            cuisine = record.category
            tags = set(record.tags)
        if positive:
            if cuisine:
                liked_cuisines.add(cuisine)
            liked_tags.update(tags)
        if negative:
            if cuisine:
                disliked_cuisines.add(cuisine)
            disliked_tags.update(tags)

    return {
        "direct": direct,
        "liked_cuisines": liked_cuisines,
        "liked_tags": liked_tags,
        "disliked_cuisines": disliked_cuisines,
        "disliked_tags": disliked_tags,
    }


def restaurant_state_signals(user, *, days: int = 30) -> dict[str, float]:
    """Visit status is restaurant-only; recipe ranking never calls this."""
    since = timezone.now() - timedelta(days=days)
    weights = {
        "want_to_go": 0.03,
        "visited": 0.0,
        "favorite": 0.06,
        "none": 0.0,
    }
    return {
        f"rest-{state.restaurant_id}": weights.get(state.visit_status, 0.0)
        for state in RestaurantState.objects.filter(
            user=user,
            updated_at__gte=since,
        )
    }
