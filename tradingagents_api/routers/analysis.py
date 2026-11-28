"""Analysis lifecycle endpoints: start, stream progress, retrieve report."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date as _date, datetime
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException
from starlette.responses import StreamingResponse

from ..runner import IdempotencyConflictError, TooManyTasksError, get_task, submit_analysis
from ..schemas import AnalyzeRequest, AnalyzeResponse

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/api/analyze", response_model=AnalyzeResponse)
async def start_analyze(
    request: AnalyzeRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=128),
):
    """Start a new analysis task and return its ID immediately.

    Idempotent: a repeated ``Idempotency-Key`` (or an identical request that
    is still running) returns the existing task with ``status="existing"``.
    Returns 429 when too many analyses are active.
    """
    try:
        task_id, created = submit_analysis(request, idempotency_key)
        return AnalyzeResponse(task_id=task_id, status="started" if created else "existing")
    except TooManyTasksError as exc:
        raise HTTPException(
            status_code=429,
            detail=f"分析任务过多，请稍后再试 ({exc})",
            headers={"Retry-After": "30"},
        ) from exc
    except IdempotencyConflictError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Failed to start analysis: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to start analysis: {exc}") from exc


@router.get("/api/analyze/{task_id}/stream")
async def stream_progress(task_id: str):
    """SSE endpoint that streams analysis progress events.

    Emits events of type 'progress', 'complete', or 'error'.
    Polls the task state every 0.5 seconds and sends new events as they appear.
    """
    task = get_task(task_id)
    if task is None:
        async def immediate_error():
            yield f"data: {json.dumps({'error': 'Task not found'})}\n\n"
        return StreamingResponse(immediate_error(), media_type="text/event-stream")

    async def event_generator():
        seen = 0
        logger.info("[sse] Starting SSE stream for task %s", task_id)
        while True:
            task = get_task(task_id)
            if task is None:
                yield f"data: {json.dumps({'error': 'Task not found'})}\n\n"
                break

            with task._lock:
                current_events = list(task.events)
                current_status = task.status
                current_ticker = task.ticker
                current_signal = task.signal
                current_error = task.error

            for event in current_events[seen:]:
                yield f"event: progress\ndata: {event.model_dump_json()}\n\n"
            seen = len(current_events)

            tokens = task.flush_tokens()
            if tokens:
                latest_per_agent: dict[str, str] = {}
                for tok in tokens:
                    latest_per_agent[tok.agent] = tok.token
                for agent, text in latest_per_agent.items():
                    yield f"event: token\ndata: {json.dumps({'agent': agent, 'token': text})}\n\n"

            if current_status == "completed":
                yield (
                    f"event: complete\ndata: "
                    f"{json.dumps({'ticker': current_ticker, 'signal': current_signal})}\n\n"
                )
                break

            if current_status == "error":
                err_payload = json.dumps({'message': current_error or 'Unknown error'})
                yield f"event: task_error\ndata: {err_payload}\n\n"
                yield f"event: error\ndata: {err_payload}\n\n"
                await asyncio.sleep(0.1)
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/api/report/{task_id}")
async def get_report(task_id: str):
    """Return the completed analysis report for a task."""
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status == "running" or task.status == "pending":
        raise HTTPException(status_code=202, detail="Analysis still in progress")
    if task.status == "error":
        raise HTTPException(status_code=500, detail=f"Analysis failed: {task.error}")
    if task.report is None:
        raise HTTPException(status_code=404, detail="Report not yet available")

    return task.report


@router.get("/api/report/{task_id}/sections/{section}")
async def get_report_section(task_id: str, section: str):
    """Return a single section of the report."""
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != "completed" or task.report is None:
        raise HTTPException(status_code=404, detail="Report not yet available")
    if section not in task.report.sections:
        raise HTTPException(
            status_code=404,
            detail=f"Section '{section}' not found. Available: {list(task.report.sections.keys())}",
        )

    return {"section": section, "content": task.report.sections[section]}


# ---------------------------------------------------------------------------
# Checkpoints
# ---------------------------------------------------------------------------


@router.get("/api/checkpoints")
async def list_checkpoints():
    """List all resumable checkpoint databases.

    Returns a list of tickers that have checkpoint files on disk, along
    with metadata (file size, modification time) so the GUI can show
    which analyses can be resumed.
    """
    from tradingagents.default_config import DEFAULT_CONFIG

    data_dir = DEFAULT_CONFIG.get("data_cache_dir", str(Path.home() / ".tradingagents"))
    cp_dir = Path(data_dir) / "checkpoints"

    if not cp_dir.exists():
        return {"checkpoints": []}

    checkpoints = []
    for db_file in cp_dir.glob("*.db"):
        stat = db_file.stat()
        checkpoints.append({
            "ticker": db_file.stem,
            "file": str(db_file),
            "size_bytes": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        })

    return {"checkpoints": checkpoints}


@router.get("/api/checkpoints/{ticker}")
async def get_checkpoint_info(ticker: str):
    """Check if a resumable checkpoint exists for a specific ticker.

    Returns the checkpoint step number if one exists, otherwise null.
    The GUI can use this to show a "继续分析" button.
    """
    from tradingagents.default_config import DEFAULT_CONFIG
    from tradingagents.graph.checkpointer import checkpoint_step

    data_dir = DEFAULT_CONFIG.get("data_cache_dir", str(Path.home() / ".tradingagents"))
    today = _date.today().isoformat()

    step = checkpoint_step(data_dir, ticker, today)
    if step is not None:
        return {
            "ticker": ticker,
            "has_checkpoint": True,
            "step": step,
            "date": today,
        }
    return {
        "ticker": ticker,
        "has_checkpoint": False,
        "step": None,
        "date": today,
    }
