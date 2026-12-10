import time
from collections.abc import Iterator
from datetime import UTC, datetime
from functools import wraps
from typing import Any, TypedDict

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone
from langgraph.graph import END, START, StateGraph

from mainapp.models import Restaurant
from mainapp.providers import (
    GeoPoint,
    ProviderError,
    get_content_provider,
    haversine_m,
)

from .explanation import decision_summary as build_decision_summary
from .explanation import recipe_reason, restaurant_reason
from .feedback_signals import feedback_signals, restaurant_state_signals
from .geo import resolve_location
from .intent import detect_intent
from .payloads import (
    map_state,
    profile_payload,
    recipe_payload,
    recommendation_result,
    restaurant_payload,
    trace_event,
)
from .profile import ensure_profile
from .ranking import rank_recipes, rank_restaurants
from .retrieval import (
    recipe_candidates,
    restaurant_candidates,
    restaurant_provider_pois,
)
from .rules import active_constraints, apply_hard_constraints, constraint_codes


class AgentState(TypedDict, total=False):
    user: Any
    payload: dict
    request_id: str
    conversation_id: str
    query: str
    intent: str
    intent_confidence: float
    slots: dict
    radius_m: int
    profile: Any
    profile_snapshot: dict
    constraints: list[Any]
    constraints_applied: list[str]
    location: GeoPoint
    location_fallback: bool
    recipes: list[dict]
    restaurants: list[dict]
    provider_pois: list[Any]
    restaurant_started_at: datetime
    restaurant_fetch_ms: int
    restaurant_provider_error: Any
    supervisor_trace: list[dict]
    context_trace: list[dict]
    recipe_trace: list[dict]
    restaurant_trace: list[dict]
    recipe_partial_errors: list[dict]
    restaurant_partial_errors: list[dict]
    trace: list[dict]
    intent_ms: int
    profile_ms: int
    geo_ms: int
    recipe_ms: int
    restaurant_ms: int
    recipe_ranking_ms: int
    restaurant_ranking_ms: int
    explain_ms: int
    timings: dict
    degraded_reasons: list[dict]
    partial_errors: list[dict]
    decision_summary: str
    result: dict


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


DEFAULT_NODE_BUDGETS = {
    "recipe_agent": 6.0,
    "restaurant_agent": 8.0,
    "content": 5.0,
}


class NodeBudgetExceeded(Exception):
    """节点预算耗尽，按 Provider 失败路径降级。"""

    code = "NODE_TIMEOUT"

    def __init__(self, message: str = "节点执行超时"):
        super().__init__(message)


def node_budget(node: str) -> float:
    budgets = {
        **DEFAULT_NODE_BUDGETS,
        **(getattr(settings, "RECOMMENDATION_NODE_BUDGETS", None) or {}),
    }
    if node in budgets:
        return float(budgets[node])
    return float(getattr(settings, "RECOMMENDATION_NODE_TIMEOUT", 10.0))


def _db_worker(node):
    @wraps(node)
    def wrapped(state: AgentState) -> dict:
        close_old_connections()
        try:
            return node(state)
        finally:
            close_old_connections()

    return wrapped


def _done_trace(
    agent: str,
    label: str,
    detail: str,
    *,
    started: datetime,
    duration_ms: int,
    status: str = "done",
) -> dict:
    return trace_event(
        agent,
        label,
        status,
        detail,
        started_at=started,
        ended_at=datetime.now(UTC),
        duration_ms=duration_ms,
    )


def _fallback_restaurants(
    query: str,
    slots: dict,
    location: GeoPoint,
    radius_m: int,
    limit: int,
) -> list[dict]:
    results = []
    for restaurant in Restaurant.objects.all()[:160]:
        distance = haversine_m(
            location,
            GeoPoint(restaurant.lat, restaurant.lng, source="poi"),
        )
        if distance <= radius_m:
            results.append(
                {
                    "restaurant": restaurant,
                    "distance_m": distance,
                    "semantic": 0.35,
                }
            )
    results.sort(key=lambda item: item["distance_m"])
    return results[:limit]


def _retry(callable_, *, attempts: int = 2):
    last_error = None
    for attempt in range(attempts):
        try:
            return callable_()
        except ProviderError as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(0.05 * (attempt + 1))
    raise last_error


def supervisor_node(state: AgentState) -> dict:
    started = datetime.now(UTC)
    start = time.perf_counter()
    intent = detect_intent(
        state["query"],
        client_context=state["payload"].get("client_context"),
        options=state["payload"].get("options"),
    )
    duration = _elapsed_ms(start)
    trace = [
        _done_trace(
            "supervisor",
            "Supervisor",
            "LangGraph 已生成执行计划",
            started=started,
            duration_ms=duration,
        ),
        _done_trace(
            "intent",
            "意图路由",
            f"{intent.intent} · 置信度 {intent.confidence:.2f}",
            started=started,
            duration_ms=duration,
        ),
    ]
    radius_m = int(
        intent.slots.get("radius_m")
        or state["payload"].get("options", {}).get("radius_m")
        or 3000
    )
    return {
        "intent": intent.intent,
        "intent_confidence": intent.confidence,
        "slots": intent.slots,
        "radius_m": radius_m,
        "supervisor_trace": trace,
        "intent_ms": duration,
    }


@_db_worker
def context_node(state: AgentState) -> dict:
    profile = ensure_profile(state["user"])
    constraints = list(active_constraints(state["user"]))
    trace: list[dict] = []

    started = datetime.now(UTC)
    start = time.perf_counter()
    profile_snapshot = profile_payload(profile, constraints)
    profile_ms = _elapsed_ms(start)
    trace.extend(
        [
            _done_trace(
                "profile",
                "用户画像",
                "已加载口味、预算与人数偏好",
                started=started,
                duration_ms=profile_ms,
            ),
            _done_trace(
                "health_constraint",
                "健康约束",
                f"启用 {len([item for item in constraints if item.active])} 项约束",
                started=started,
                duration_ms=profile_ms,
            ),
        ]
    )

    started = datetime.now(UTC)
    start = time.perf_counter()
    location, location_fallback = resolve_location(
        state["payload"].get("location"),
        profile,
    )
    geo_ms = _elapsed_ms(start)
    trace.append(
        _done_trace(
            "location",
            "位置感知",
            "使用画像位置" if location_fallback else "使用浏览器定位",
            started=started,
            duration_ms=geo_ms,
        )
    )
    return {
        "profile": profile,
        "profile_snapshot": profile_snapshot,
        "constraints": constraints,
        "constraints_applied": constraint_codes(constraints),
        "location": location,
        "location_fallback": location_fallback,
        "radius_m": int(
            state["slots"].get("radius_m") or profile.default_radius_m
        ),
        "context_trace": trace,
        "profile_ms": profile_ms,
        "geo_ms": geo_ms,
    }


@_db_worker
def recipe_node(state: AgentState) -> dict:
    started = datetime.now(UTC)
    start = time.perf_counter()
    slots = state["slots"]
    budget = node_budget("recipe_agent")
    if budget <= 0:
        return _recipe_timeout(started, start, budget)

    candidates = recipe_candidates(state["query"], slots)
    if time.perf_counter() - start > budget:
        return _recipe_timeout(started, start, budget)

    kept, excluded = apply_hard_constraints(
        [candidate["recipe"] for candidate in candidates],
        state["constraints"],
    )
    semantic_by_id = {
        candidate["recipe"].pk: candidate["semantic"]
        for candidate in candidates
    }
    rank_input = [
        {
            "recipe": item["recipe"],
            "semantic": semantic_by_id.get(item["recipe"].pk, 0.45),
        }
        for item in kept
    ]

    rank_started = time.perf_counter()
    ranked = rank_recipes(
        rank_input,
        state["profile"],
        state["constraints"],
        slots,
        slots["max_recipes"],
        feedback=feedback_signals(state["user"], "recipe"),
    )
    recipe_ranking_ms = _elapsed_ms(rank_started)
    recipes = [
        recipe_payload(
            item["recipe"],
            score=item["score"],
            breakdown=item["breakdown"],
            reason=recipe_reason(
                item["recipe"],
                state["profile"],
                state["constraints"],
            ),
            constraints=state["constraints"],
        )
        for item in ranked
    ]
    duration = _elapsed_ms(start)
    return {
        "recipes": recipes,
        "recipe_trace": [
            _done_trace(
                "recipe_retrieval",
                "食谱检索",
                f"召回 {len(candidates)} 条，硬约束排除 {len(excluded)} 条",
                started=started,
                duration_ms=duration,
            )
        ],
        "recipe_ms": duration,
        "recipe_ranking_ms": recipe_ranking_ms,
    }


def _recipe_timeout(started: datetime, start: float, budget: float) -> dict:
    """食谱分支超预算：跳过食谱，保留餐馆分支结果。"""

    duration = _elapsed_ms(start)
    return {
        "recipes": [],
        "recipe_trace": [
            _done_trace(
                "recipe_retrieval",
                "食谱检索",
                f"节点超时 {budget:g}s，已跳过食谱推荐",
                started=started,
                duration_ms=duration,
                status="error",
            )
        ],
        "recipe_partial_errors": [
            {
                "code": "NODE_TIMEOUT",
                "provider": "recipe",
                "message": "食谱检索节点超时，本次仅返回餐馆结果",
                "recoverable": True,
            }
        ],
        "recipe_ms": duration,
        "recipe_ranking_ms": 0,
    }


def restaurant_node(state: AgentState) -> dict:
    started_at = datetime.now(UTC)
    start = time.perf_counter()
    slots = state["slots"]
    budget = node_budget("restaurant_agent")
    provider_pois = []
    if budget <= 0:
        provider_error = NodeBudgetExceeded("餐馆检索节点预算耗尽")
    else:
        # 两次重试共用同一份节点预算，避免超时重试把总耗时翻倍。
        per_attempt = min(
            float(getattr(settings, "AMAP_TIMEOUT", 4.0)),
            max(0.1, budget / 2),
        )
        try:
            provider_pois = _retry(
                lambda: restaurant_provider_pois(
                    slots,
                    state["location"],
                    radius_m=state["radius_m"],
                    timeout=per_attempt,
                )
            )
            provider_error = None
        except ProviderError as exc:
            provider_pois = []
            provider_error = exc
    return {
        "provider_pois": provider_pois,
        "restaurant_provider_error": provider_error,
        "restaurant_started_at": started_at,
        "restaurant_fetch_ms": _elapsed_ms(start),
    }


@_db_worker
def restaurant_finalize_node(state: AgentState) -> dict:
    if (
        state["intent"] not in {"restaurant", "both"}
        or state["slots"]["max_restaurants"] <= 0
    ):
        return {}

    started = state["restaurant_started_at"]
    start = time.perf_counter()
    slots = state["slots"]
    degraded_reasons: list[dict] = []
    partial_errors: list[dict] = []
    provider_error = state.get("restaurant_provider_error")
    if provider_error is not None:
        provider_message = (
            "餐馆检索节点超时，已切换到本地种子数据"
            if getattr(provider_error, "code", "") == "NODE_TIMEOUT"
            else "地图服务暂不可用，已切换到本地种子数据"
        )
        degraded_reasons.append(
            {
                "code": provider_error.code,
                "provider": "map",
                "message": provider_message,
                "cache_age_s": None,
            }
        )
        candidates = _fallback_restaurants(
            state["query"],
            slots,
            state["location"],
            state["radius_m"],
            40,
        )
    else:
        candidates = restaurant_candidates(
            state["query"],
            slots,
            state["location"],
            radius_m=state["radius_m"],
            limit=40,
            provider_pois=state.get("provider_pois", []),
        )

    rank_started = time.perf_counter()
    feedback = feedback_signals(state["user"], "restaurant")
    feedback["direct"].update(
        {
            item_id: feedback["direct"].get(item_id, 0.0) + delta
            for item_id, delta in restaurant_state_signals(state["user"]).items()
        }
    )
    ranked = rank_restaurants(
        candidates,
        state["profile"],
        slots,
        slots["max_restaurants"],
        feedback=feedback,
    )
    restaurant_ranking_ms = _elapsed_ms(rank_started)

    content_deadline = time.perf_counter() + node_budget("content")
    content_failed = False
    restaurants = []
    for item in ranked:
        restaurant = item["restaurant"]
        content_links = []
        if slots.get("include_content") and not content_failed:
            if time.perf_counter() >= content_deadline:
                content_failed = True
                partial_errors.append(
                    {
                        "code": "NODE_TIMEOUT",
                        "provider": "content",
                        "message": "内容聚合节点超时，已跳过剩余探店链接",
                        "recoverable": True,
                    }
                )
            else:
                try:
                    content_links = _retry(
                        lambda: get_content_provider().search(
                            "restaurant",
                            f"rest-{restaurant.pk}",
                            f"{restaurant.name} {restaurant.category}",
                        )
                    )
                except ProviderError as exc:
                    content_failed = True
                    partial_errors.append(
                        {
                            "code": exc.code,
                            "provider": "content",
                            "message": "内容链接暂不可用，推荐结果不受影响",
                            "recoverable": True,
                        }
                    )
        restaurants.append(
            restaurant_payload(
                restaurant,
                distance_m=item["distance_m"],
                score=item["score"],
                breakdown=item["breakdown"],
                reason=restaurant_reason(
                    restaurant,
                    item["distance_m"],
                    slots.get("budget_per_person"),
                ),
                content_links=content_links,
            )
        )

    duration = _elapsed_ms(start)
    total_duration = state.get("restaurant_fetch_ms", 0) + duration
    return {
        "restaurants": restaurants,
        "restaurant_trace": [
            _done_trace(
                "restaurant_retrieval",
                "餐馆检索",
                f"半径 {state['radius_m']} 米，返回 {len(restaurants)} 家",
                started=started,
                duration_ms=total_duration,
            )
        ],
        "restaurant_ms": total_duration,
        "restaurant_ranking_ms": restaurant_ranking_ms,
        "degraded_reasons": degraded_reasons,
        "restaurant_partial_errors": partial_errors,
    }


def route_branches(state: AgentState) -> tuple[str, ...]:
    branches = []
    intent = state["intent"]
    slots = state["slots"]
    if intent in {"recipe", "both"} and slots["max_recipes"] > 0:
        branches.append("recipe_agent")
    if intent in {"restaurant", "both"} and slots["max_restaurants"] > 0:
        branches.append("restaurant_agent")
    return tuple(branches or ("join",))


def join_node(state: AgentState) -> dict:
    return {}


def merge_node(state: AgentState) -> dict:
    started = datetime.now(UTC)
    ranking_ms = (
        state.get("recipe_ranking_ms", 0)
        + state.get("restaurant_ranking_ms", 0)
    )
    ranking_trace = _done_trace(
        "ranking",
        "个性化排序",
        "硬过滤后完成加权与 MMR 多样性重排",
        started=started,
        duration_ms=ranking_ms,
    )
    trace = [
        *state.get("supervisor_trace", []),
        *state.get("context_trace", []),
        *state.get("recipe_trace", []),
        *state.get("restaurant_trace", []),
        ranking_trace,
    ]
    timings = {
        "intent_ms": state.get("intent_ms", 0),
        "profile_ms": state.get("profile_ms", 0),
        "recipe_ms": state.get("recipe_ms", 0),
        "restaurant_ms": state.get("restaurant_ms", 0),
        "geo_ms": state.get("geo_ms", 0),
        "ranking_ms": ranking_ms,
        "explain_ms": 0,
        "total_ms": 0,
    }
    partial_errors = [
        *state.get("recipe_partial_errors", []),
        *state.get("restaurant_partial_errors", []),
    ]
    return {
        "trace": trace,
        "timings": timings,
        "partial_errors": partial_errors,
    }


def explain_node(state: AgentState) -> dict:
    started = datetime.now(UTC)
    start = time.perf_counter()
    decision = build_decision_summary(
        state["intent"],
        len(state.get("recipes", [])),
        len(state.get("restaurants", [])),
    )
    duration = _elapsed_ms(start)
    trace = [
        *state["trace"],
        _done_trace(
            "explanation",
            "推荐解释",
            "已生成可追溯理由",
            started=started,
            duration_ms=duration,
        ),
    ]
    timings = {**state["timings"], "explain_ms": duration}
    return {
        "decision_summary": decision,
        "trace": trace,
        "timings": timings,
        "explain_ms": duration,
    }


def finalize_node(state: AgentState) -> dict:
    degraded_reasons = state.get("degraded_reasons", [])
    degraded = bool(degraded_reasons)
    map_reason = None
    if degraded_reasons:
        map_reason = {
            "MAP_KEY_MISSING": "map_key_missing",
            "PROVIDER_TIMEOUT": "provider_timeout",
            "PROVIDER_UNAVAILABLE": "provider_timeout",
            "NODE_TIMEOUT": "provider_timeout",
        }.get(degraded_reasons[0]["code"], "provider_timeout")
    result = recommendation_result(
        session_id="pending",
        request_id=state["request_id"],
        conversation_id=state["conversation_id"],
        intent=state["intent"],
        confidence=state["intent_confidence"],
        decision=state["decision_summary"],
        location_fallback=state["location_fallback"],
        degraded=degraded,
        degraded_reasons=degraded_reasons,
        partial_errors=state.get("partial_errors", []),
        constraints_applied=state["constraints_applied"],
        timings=state["timings"],
        recipes=state.get("recipes", []),
        restaurants=state.get("restaurants", []),
        trace=state["trace"],
        map_payload=map_state(map_reason),
        generated_at=timezone.now(),
    )
    return {"result": result}


def build_recommendation_graph():
    graph = StateGraph(AgentState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("context", context_node)
    graph.add_node("recipe_agent", recipe_node)
    graph.add_node("restaurant_agent", restaurant_node)
    graph.add_node("join", join_node)
    graph.add_node("restaurant_finalize", restaurant_finalize_node)
    graph.add_node("merge", merge_node)
    graph.add_node("explain", explain_node)
    graph.add_node("finalize", finalize_node)
    graph.add_edge(START, "supervisor")
    graph.add_edge("supervisor", "context")
    graph.add_conditional_edges(
        "context",
        route_branches,
        ["recipe_agent", "restaurant_agent", "join"],
    )
    graph.add_edge("recipe_agent", "join")
    graph.add_edge("restaurant_agent", "join")
    graph.add_edge("join", "restaurant_finalize")
    graph.add_edge("restaurant_finalize", "merge")
    graph.add_edge("merge", "explain")
    graph.add_edge("explain", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


RECOMMENDATION_GRAPH = build_recommendation_graph()


# 图节点到用户可见轨迹的映射。节点开始时发 running，结束时补真实 trace。
NODE_PROGRESS: dict[str, list[tuple[str, str, str]]] = {
    "supervisor": [
        ("supervisor", "Supervisor", "LangGraph 正在生成执行计划"),
        ("intent", "意图路由", "正在判断食谱、餐馆或双场景"),
    ],
    "context": [
        ("profile", "用户画像", "正在加载口味、预算与人数偏好"),
        ("health_constraint", "健康约束", "正在应用硬性健康约束"),
        ("location", "位置感知", "正在解析定位"),
    ],
    "recipe_agent": [
        ("recipe_retrieval", "食谱检索", "正在召回并过滤食谱"),
    ],
    "restaurant_agent": [
        ("restaurant_retrieval", "餐馆检索", "正在检索附近餐馆 POI"),
    ],
    "merge": [
        ("ranking", "个性化排序", "正在加权与多样性重排"),
    ],
    "explain": [
        ("explanation", "推荐解释", "正在生成可追溯理由"),
    ],
}

_NODE_TRACE_FIELDS = {
    "supervisor": "supervisor_trace",
    "context": "context_trace",
    "recipe_agent": "recipe_trace",
    "restaurant_finalize": "restaurant_trace",
}


def _node_done_events(node: str, result: dict) -> list[dict]:
    field = _NODE_TRACE_FIELDS.get(node)
    if field:
        return [
            {"type": "agent_done", "event": event}
            for event in result.get(field) or []
            if isinstance(event, dict)
        ]
    if node in {"merge", "explain"}:
        trace = result.get("trace") or []
        if trace and isinstance(trace[-1], dict):
            return [{"type": "agent_done", "event": trace[-1]}]
    return []


def _skipped_branch_events(result: dict) -> list[dict]:
    slots = result.get("slots") or {}
    if "max_recipes" not in slots or "max_restaurants" not in slots:
        return []
    branches = set(
        route_branches(
            {
                "intent": result.get("intent", ""),
                "slots": slots,
            }
        )
    )
    events = []
    if "recipe_agent" not in branches:
        events.append(
            {
                "type": "agent_skipped",
                "agent": "recipe_retrieval",
                "label": "食谱检索",
                "detail": "本次不需要食谱推荐",
            }
        )
    if "restaurant_agent" not in branches:
        events.append(
            {
                "type": "agent_skipped",
                "agent": "restaurant_retrieval",
                "label": "餐馆检索",
                "detail": "本次不需要餐馆推荐",
            }
        )
    return events


def iter_graph_events(state: AgentState) -> Iterator[dict]:
    """在图执行时逐节点产出进度事件，最后产出完整状态。

    事件类型：
    - ``agent_running``: 节点开始，前端可立即把对应轨迹行置为 running。
    - ``agent_done``: 节点结束，携带节点真实产出的 trace 事件。
    - ``agent_skipped``: 当前意图下未调度的分支。
    - ``final``: 图执行完毕，``state`` 为合并后的最终状态。
    """

    final_state: dict = {}
    for mode, chunk in RECOMMENDATION_GRAPH.stream(
        state,
        stream_mode=["debug", "values"],
    ):
        if mode != "debug":
            if chunk:
                final_state = chunk
            continue

        kind = chunk.get("type")
        payload = chunk.get("payload") or {}
        node = payload.get("name")
        if kind == "task" and node in NODE_PROGRESS:
            for agent, label, detail in NODE_PROGRESS[node]:
                yield {
                    "type": "agent_running",
                    "agent": agent,
                    "label": label,
                    "detail": detail,
                }
        elif kind == "task_result" and (
            node in NODE_PROGRESS or node in _NODE_TRACE_FIELDS
        ):
            result = payload.get("result") or {}
            yield from _node_done_events(node, result)
            if node == "supervisor":
                yield from _skipped_branch_events(result)

    yield {"type": "final", "state": final_state}
