"""Conversational agent API.

Chat is advisory and read-only, except for the writer's ``create_writer_job``
confirmation endpoint, which reuses the existing approved-plan handoff gate.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.database import SessionLocal, get_db
from app.dependencies import require_writer
from app.models import ChatMessage, ChatThread
from app.models.user import User
from app.services import rate_limit
from app.services.agents import chat as chat_service

router = APIRouter()
settings = get_settings()


class ThreadCreate(BaseModel):
    agent_type: str = "writer"
    brand: str | None = None
    title: str | None = None
    job_id: UUID | None = None  # Zeus mission scope (optional)
    run_id: UUID | None = None  # Zeus Analyst scope (optional, analyst only)
    keyword: str | None = None
    domain: str | None = None


class MessageCreate(BaseModel):
    content: str


def _get_thread(db: DBSession, thread_id: UUID, user: User) -> ChatThread:
    thread = db.query(ChatThread).filter(ChatThread.id == thread_id, ChatThread.user_id == user.id).first()
    if thread is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return thread


def _enforce_limits(db: DBSession, user: User) -> None:
    allowed, retry_after = rate_limit.check_message_rate(user.id)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many messages. Please wait a moment before sending another.",
            headers={"Retry-After": str(retry_after)},
        )
    if not rate_limit.check_token_budget(db, user.id):
        raise HTTPException(
            status_code=429,
            detail="Your daily chat token budget is used up. Try again later.",
            headers={"Retry-After": "3600"},
        )


def _sse_response(generator) -> StreamingResponse:
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post("/chat/threads", status_code=201)
def create_thread(
    body: ThreadCreate,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    if body.agent_type not in chat_service.AGENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown agent type '{body.agent_type}'")
    if body.brand is not None and body.brand not in chat_service.REAL_BRANDS:
        raise HTTPException(status_code=400, detail=f"Unknown brand '{body.brand}'")

    job_brand: str | None = None
    if body.job_id is not None:
        from app.models.job import AgentJob

        job = db.query(AgentJob).filter(AgentJob.id == body.job_id).first()
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.brand in chat_service.REAL_BRANDS:
            job_brand = job.brand

    run_brand: str | None = None
    if body.run_id is not None:
        if body.job_id is not None:
            raise HTTPException(status_code=400, detail="A thread cannot be scoped to both a job and a run.")
        if body.agent_type != "analyst":
            raise HTTPException(status_code=400, detail="Run scope is only for analyst threads.")
        if not body.keyword:
            raise HTTPException(status_code=400, detail="Run-scoped threads require a keyword.")
        from app.models.analysis import AnalysisRun
        from app.services.zeus import analyst_signal_for_run

        if db.query(AnalysisRun).filter(AnalysisRun.id == body.run_id).first() is None:
            raise HTTPException(status_code=404, detail="Analysis run not found")
        signal = analyst_signal_for_run(db, body.run_id, body.keyword, body.domain)
        if signal is None:
            raise HTTPException(
                status_code=404,
                detail="No analyst signal for that keyword in that run.",
            )
        if signal.brand in chat_service.REAL_BRANDS:
            run_brand = signal.brand

    thread = ChatThread(
        user_id=user.id,
        agent_type=body.agent_type,
        brand=body.brand or job_brand or run_brand,
        job_id=body.job_id,
        run_id=body.run_id,
        keyword=body.keyword,
        domain=body.domain,
        title=(body.title or "New chat")[:200],
    )
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return chat_service.serialize_thread(thread, 0)


@router.get("/chat/threads")
def list_threads(
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(ChatThread, func.count(ChatMessage.id))
        .outerjoin(ChatMessage, ChatMessage.thread_id == ChatThread.id)
        .filter(ChatThread.user_id == user.id)
        .group_by(ChatThread.id)
        .order_by(ChatThread.updated_at.desc())
        .all()
    )
    return {"threads": [chat_service.serialize_thread(thread, count) for thread, count in rows]}


@router.get("/chat/threads/{thread_id}")
def get_thread(
    thread_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    thread = _get_thread(db, thread_id, user)
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.thread_id == thread.id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )
    return {
        "thread": chat_service.serialize_thread(thread, len(messages)),
        "messages": [chat_service.serialize_message(m) for m in messages],
    }


@router.delete("/chat/threads/{thread_id}")
def delete_thread(
    thread_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    thread = _get_thread(db, thread_id, user)
    db.query(ChatMessage).filter(ChatMessage.thread_id == thread.id).delete()
    db.delete(thread)
    db.commit()
    return {"deleted": True}


@router.post("/chat/threads/{thread_id}/messages")
def send_message(
    thread_id: UUID,
    body: MessageCreate,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    thread = _get_thread(db, thread_id, user)
    _enforce_limits(db, user)
    try:
        message = chat_service.complete_turn(db, thread, body.content)
    except chat_service.ChatError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return chat_service.serialize_message(message)


@router.post("/chat/threads/{thread_id}/messages/stream")
def stream_message(
    thread_id: UUID,
    body: MessageCreate,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    # Validate ownership, input, and limits before the response starts. The
    # stream then uses its own session: FastAPI closes yield-dependencies
    # before a StreamingResponse body is consumed.
    _get_thread(db, thread_id, user)
    content = (body.content or "").strip()
    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    if len(content) > chat_service.MAX_USER_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Message is too long (max {chat_service.MAX_USER_CHARS} characters).",
        )
    _enforce_limits(db, user)

    # Capture the scalar id: the request-scoped User is detached once the
    # StreamingResponse starts (FastAPI closes yield-dependencies first).
    user_id = user.id
    if not rate_limit.acquire_stream_slot(user_id):
        raise HTTPException(
            status_code=429,
            detail="An answer is already being generated for your account.",
            headers={"Retry-After": "5"},
        )

    async def event_stream():
        try:
            with SessionLocal() as stream_db:
                thread = (
                    stream_db.query(ChatThread)
                    .filter(ChatThread.id == thread_id, ChatThread.user_id == user_id)
                    .first()
                )
                if thread is None:
                    yield chat_service.sse_frame("error", {"detail": "Thread not found."})
                    return
                async for frame in chat_service.stream_turn(stream_db, thread, content):
                    yield frame
        finally:
            rate_limit.release_stream_slot(user_id)

    return _sse_response(event_stream())


@router.post("/chat/threads/{thread_id}/messages/{message_id}/regenerate")
def regenerate_message(
    thread_id: UUID,
    message_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    """Re-answer the last question, replacing its assistant message."""
    thread = _get_thread(db, thread_id, user)
    message = (
        db.query(ChatMessage).filter(ChatMessage.id == message_id, ChatMessage.thread_id == thread.id).first()
    )
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    if message.role != "assistant":
        raise HTTPException(status_code=400, detail="Only an assistant answer can be regenerated.")

    last = (
        db.query(ChatMessage)
        .filter(ChatMessage.thread_id == thread.id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .first()
    )
    if last is None or last.id != message.id:
        raise HTTPException(status_code=409, detail="Only the most recent answer can be regenerated.")
    if message.action_status == "created":
        raise HTTPException(
            status_code=409,
            detail="This answer already started a job; start a new request instead.",
        )
    has_question = (
        db.query(ChatMessage).filter(ChatMessage.thread_id == thread.id, ChatMessage.role == "user").count()
    )
    if has_question == 0:
        raise HTTPException(status_code=409, detail="There is no question to regenerate.")

    _enforce_limits(db, user)
    user_id = user.id
    if not rate_limit.acquire_stream_slot(user_id):
        raise HTTPException(
            status_code=429,
            detail="An answer is already being generated for your account.",
            headers={"Retry-After": "5"},
        )

    db.query(ChatMessage).filter(ChatMessage.id == message.id).delete()
    db.commit()

    async def event_stream():
        try:
            with SessionLocal() as stream_db:
                thread = (
                    stream_db.query(ChatThread)
                    .filter(ChatThread.id == thread_id, ChatThread.user_id == user_id)
                    .first()
                )
                if thread is None:
                    yield chat_service.sse_frame("error", {"detail": "Thread not found."})
                    return
                async for frame in chat_service.stream_turn(stream_db, thread, None, persist_user=False):
                    yield frame
        finally:
            rate_limit.release_stream_slot(user_id)

    return _sse_response(event_stream())


@router.get("/chat/usage")
def chat_usage(
    days: int = 30,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    days = max(1, min(days, 365))
    since = datetime.now(UTC) - timedelta(days=days)
    rows = (
        db.query(
            ChatMessage.model,
            ChatMessage.input_tokens,
            ChatMessage.output_tokens,
            ChatMessage.created_at,
        )
        .join(ChatThread, ChatThread.id == ChatMessage.thread_id)
        .filter(
            ChatThread.user_id == user.id,
            ChatMessage.role == "assistant",
            ChatMessage.created_at >= since,
        )
        .all()
    )

    input_price = settings.chat_input_price_per_mtok
    output_price = settings.chat_output_price_per_mtok
    prices_configured = input_price > 0 or output_price > 0

    def estimate(input_tokens: int, output_tokens: int) -> float | None:
        if not prices_configured:
            return None
        return round(
            input_tokens * input_price / 1_000_000 + output_tokens * output_price / 1_000_000,
            4,
        )

    totals = {"messages": 0, "input_tokens": 0, "output_tokens": 0}
    by_day: dict[str, dict] = {}
    by_model: dict[str, dict] = {}
    for model, input_tokens, output_tokens, created_at in rows:
        input_tokens = int(input_tokens or 0)
        output_tokens = int(output_tokens or 0)
        day = created_at.date().isoformat() if created_at else "unknown"
        model_name = model or "unknown"
        for bucket in (
            totals,
            by_day.setdefault(day, {"date": day, "messages": 0, "input_tokens": 0, "output_tokens": 0}),
            by_model.setdefault(
                model_name,
                {"model": model_name, "messages": 0, "input_tokens": 0, "output_tokens": 0},
            ),
        ):
            bucket["messages"] += 1
            bucket["input_tokens"] += input_tokens
            bucket["output_tokens"] += output_tokens

    for bucket in [totals, *by_day.values(), *by_model.values()]:
        cost = estimate(bucket["input_tokens"], bucket["output_tokens"])
        if cost is not None:
            bucket["estimated_cost_usd"] = cost

    return {
        "days": days,
        "totals": totals,
        "by_day": sorted(by_day.values(), key=lambda item: item["date"]),
        "by_model": sorted(by_model.values(), key=lambda item: item["model"]),
        "prices_configured": prices_configured,
        "budget": {
            "enforced": settings.chat_rate_limit_enabled,
            "daily_tokens": settings.chat_daily_token_budget,
            "used_24h": rate_limit.daily_token_usage(db, user.id),
        },
    }


@router.post("/chat/threads/{thread_id}/messages/{message_id}/confirm-action", status_code=201)
def confirm_action(
    thread_id: UUID,
    message_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    thread = _get_thread(db, thread_id, user)
    message = (
        db.query(ChatMessage).filter(ChatMessage.id == message_id, ChatMessage.thread_id == thread.id).first()
    )
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")

    try:
        job = chat_service.confirm_action(db, thread, message, user)
    except chat_service.ChatError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    return {
        "job_id": str(job.id),
        "job_url": f"/jobs/{job.id}",
        "status": job.status,
        "message": chat_service.serialize_message(message),
    }
