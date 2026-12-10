import hashlib
import json
import logging
import time
import uuid
from collections.abc import Iterator
from datetime import timedelta

from django.db import close_old_connections, transaction
from django.utils import timezone

from mainapp.exceptions import ApiError
from mainapp.models import (
    Conversation,
    Message,
    RecommendationItem,
    RecommendationSession,
)

from .agent_graph import iter_graph_events

logger = logging.getLogger(__name__)


def _fingerprint(payload: dict) -> str:
    relevant = {
        "query": payload.get("query"),
        "conversation_id": payload.get("conversation_id"),
        "location": payload.get("location"),
        "client_context": payload.get("client_context"),
        "options": payload.get("options"),
    }
    encoded = json.dumps(
        relevant,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _conversation_for(user, conversation_id: str | None) -> Conversation:
    if conversation_id:
        conversation = Conversation.objects.filter(
            user=user,
            session_key=conversation_id,
        ).first()
        if conversation:
            return conversation
        if Conversation.objects.filter(session_key=conversation_id).exists():
            raise ApiError("NOT_FOUND", "会话不存在", status_code=404)
        return Conversation.objects.create(
            user=user,
            session_key=conversation_id,
            title="",
        )
    return Conversation.objects.create(
        user=user,
        session_key=f"conv_{uuid.uuid4().hex[:16]}",
        title="",
    )


def begin_recommendation(user, payload: dict) -> dict:
    """幂等预检并分配会话标识。

    该函数在返回 StreamingHttpResponse 之前调用，因此 404/409 这类预检错误
    仍能以普通 JSON 错误响应返回，而不是半截 SSE 流。
    """

    fingerprint = _fingerprint(payload)
    client_request_id = payload.get("client_request_id") or None

    if client_request_id:
        window_start = timezone.now() - timedelta(minutes=10)
        existing = RecommendationSession.objects.filter(
            user=user,
            client_request_id=client_request_id,
            created_at__gte=window_start,
        ).exclude(status="failed").first()
        if existing:
            if existing.request_fingerprint != fingerprint:
                raise ApiError(
                    "IDEMPOTENCY_CONFLICT",
                    "同一个 client_request_id 对应了不同请求",
                    status_code=409,
                )
            return {
                "session_id": str(existing.id),
                "conversation": existing.conversation,
                "query": existing.query,
                "fingerprint": fingerprint,
                "client_request_id": client_request_id,
                "replay": existing,
                "started_at": time.perf_counter(),
            }

    conversation = _conversation_for(user, payload.get("conversation_id"))
    query = payload["query"].strip()
    if not conversation.title:
        conversation.title = query[:30]
        conversation.save(update_fields=["title", "updated_at"])

    return {
        "session_id": str(uuid.uuid4()),
        "conversation": conversation,
        "query": query,
        "fingerprint": fingerprint,
        "client_request_id": client_request_id,
        "replay": None,
        "started_at": time.perf_counter(),
    }


def _initial_state(user, payload: dict, request_id: str, prepared: dict) -> dict:
    return {
        "user": user,
        "payload": payload,
        "request_id": request_id,
        "conversation_id": prepared["conversation"].session_key,
        "query": prepared["query"],
    }


def _persist_result(user, prepared: dict, graph_state: dict) -> RecommendationSession:
    result = graph_state["result"]
    total_ms = int((time.perf_counter() - prepared["started_at"]) * 1000)
    result["timings"]["total_ms"] = total_ms
    result["session_id"] = prepared["session_id"]
    result["conversation_id"] = prepared["conversation"].session_key

    with transaction.atomic():
        session = RecommendationSession.objects.create(
            id=prepared["session_id"],
            user=user,
            conversation=prepared["conversation"],
            client_request_id=prepared["client_request_id"],
            request_fingerprint=prepared["fingerprint"],
            query=prepared["query"],
            title=prepared["query"][:30],
            intent=result["intent"],
            confidence=result["confidence"],
            result_count=len(result["recipes"]) + len(result["restaurants"]),
            degraded=result["degraded"],
            latency_ms=total_ms,
            status=_result_status(result),
            result_snapshot=result,
            profile_snapshot=graph_state["profile_snapshot"],
            constraint_snapshot=[
                {
                    "code": constraint.code,
                    "severity": constraint.severity,
                    "active": constraint.active,
                }
                for constraint in graph_state["constraints"]
            ],
        )

        rank = 1
        for item in result["recipes"]:
            RecommendationItem.objects.create(
                session=session,
                rank=rank,
                item_type="recipe",
                item_id=item["id"],
                score=item["score"],
                score_breakdown=item["score_breakdown"],
                reasons=[item["reason"]],
                evidence=item["evidence"],
            )
            rank += 1
        for item in result["restaurants"]:
            RecommendationItem.objects.create(
                session=session,
                rank=rank,
                item_type="restaurant",
                item_id=item["id"],
                score=item["score"],
                score_breakdown=item["score_breakdown"],
                reasons=[item["reason"]],
                evidence=item["evidence"],
            )
            rank += 1

        Message.objects.create(
            conversation=prepared["conversation"],
            role="user",
            content=prepared["query"],
        )
        Message.objects.create(
            conversation=prepared["conversation"],
            role="assistant",
            content=result["decision_summary"],
        )

    return session


def _persist_failure(user, prepared: dict) -> None:
    try:
        RecommendationSession.objects.create(
            id=prepared["session_id"],
            user=user,
            conversation=prepared["conversation"],
            client_request_id=prepared["client_request_id"],
            request_fingerprint=prepared["fingerprint"],
            query=prepared["query"],
            title=prepared["query"][:30],
            status="failed",
            latency_ms=int((time.perf_counter() - prepared["started_at"]) * 1000),
        )
    except Exception:
        logger.exception("failed to persist failed recommendation session")


def _session_frame(prepared: dict, request_id: str) -> dict:
    return {
        "event": "session",
        "data": {
            "session_id": prepared["session_id"],
            "request_id": request_id,
            "conversation_id": prepared["conversation"].session_key,
        },
    }


def _intent_frame(result: dict) -> dict:
    return {
        "event": "intent",
        "data": {
            "intent": result["intent"],
            "confidence": result["confidence"],
            "decision_summary": result["decision_summary"],
        },
    }


def _token_frames(result: dict) -> Iterator[dict]:
    decision = result["decision_summary"]
    for index in range(0, len(decision), 12):
        yield {
            "event": "token",
            "data": {"text": decision[index : index + 12]},
        }


def _done_frame(result: dict, session_id: str, request_id: str) -> dict:
    return {
        "event": "done",
        "data": {
            "session_id": session_id,
            "request_id": request_id,
            "status": _result_status(result),
            "timings": result["timings"],
        },
    }


def _result_status(result: dict) -> str:
    if result["degraded"] or result.get("partial_errors"):
        return "partial"
    return "completed"


def _progress_frame(event: dict) -> dict | None:
    kind = event["type"]
    if kind == "agent_running":
        return {
            "event": "agent_status",
            "data": {
                "agent": event["agent"],
                "label": event["label"],
                "status": "running",
                "detail": event["detail"],
                "duration_ms": None,
            },
        }
    if kind == "agent_skipped":
        return {
            "event": "agent_status",
            "data": {
                "agent": event["agent"],
                "label": event["label"],
                "status": "skipped",
                "detail": event["detail"],
                "duration_ms": None,
            },
        }
    if kind == "agent_done":
        return {"event": "agent_status", "data": event["event"]}
    return None


def _replay_events(existing: RecommendationSession, request_id: str) -> Iterator[dict]:
    result = existing.result_snapshot
    for trace in result.get("trace", []):
        yield {
            "event": "agent_status",
            "data": {
                "agent": trace["agent"],
                "label": trace["label"],
                "status": "running",
                "detail": f"正在执行{trace['label']}",
                "duration_ms": None,
            },
        }
        yield {"event": "agent_status", "data": trace}
    yield _intent_frame(result)
    yield from _token_frames(result)
    yield {"event": "result", "data": result}
    yield _done_frame(result, str(existing.id), request_id)


def recommendation_events(
    user,
    payload: dict,
    *,
    request_id: str,
    prepared: dict,
) -> Iterator[dict]:
    """边执行边产出 SSE 事件，事件名与接口文档保持一致。"""

    close_old_connections()
    try:
        yield _session_frame(prepared, request_id)

        replay = prepared["replay"]
        if replay is not None:
            yield from _replay_events(replay, request_id)
            return

        final_state: dict = {}
        try:
            for event in iter_graph_events(
                _initial_state(user, payload, request_id, prepared)
            ):
                if event["type"] == "final":
                    final_state = event["state"]
                    continue
                frame = _progress_frame(event)
                if frame is not None:
                    yield frame
            if not final_state:
                raise RuntimeError("LangGraph 未返回最终状态")
        except Exception:
            logger.exception(
                "recommendation graph failed",
                extra={
                    "request_id": request_id,
                    "session_id": prepared["session_id"],
                },
            )
            _persist_failure(user, prepared)
            yield {
                "event": "error",
                "data": {
                    "code": "INTERNAL_ERROR",
                    "message": "推荐生成失败，请稍后重试",
                    "detail": {},
                    "recoverable": False,
                    "request_id": request_id,
                },
            }
            yield {
                "event": "done",
                "data": {
                    "session_id": prepared["session_id"],
                    "request_id": request_id,
                    "status": "failed",
                    "timings": {},
                },
            }
            return

        _persist_result(user, prepared, final_state)
        result = final_state["result"]
        yield _intent_frame(result)
        yield from _token_frames(result)
        yield {"event": "result", "data": result}
        yield _done_frame(result, prepared["session_id"], request_id)
    finally:
        close_old_connections()


def run_recommendation(user, payload: dict, *, request_id: str) -> dict:
    """非流式入口：复用同一套事件执行链路，丢弃中间进度。"""

    prepared = begin_recommendation(user, payload)
    result = None
    failure = None
    for event in recommendation_events(
        user,
        payload,
        request_id=request_id,
        prepared=prepared,
    ):
        if event["event"] == "result":
            result = event["data"]
        elif event["event"] == "error":
            failure = event["data"]

    if failure is not None or result is None:
        raise ApiError(
            "INTERNAL_ERROR",
            "推荐生成失败，请稍后重试",
            status_code=500,
            detail={"request_id": request_id},
        )

    session = RecommendationSession.objects.get(pk=prepared["session_id"])
    return {
        "session": session,
        "result": result,
        "trace": result["trace"],
        "replay": prepared["replay"] is not None,
    }
