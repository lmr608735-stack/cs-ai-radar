from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from backend.analyzer.scoring import analyze_hotspots, select_weekly_anomalies
from backend.models import PredictionCreate, PredictionUpdate
from backend.scheduler import RadarEngine

router = APIRouter(prefix="/api", tags=["radar"])


def _get_engine(request: Request) -> RadarEngine:
    return request.app.state.engine


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    engine = _get_engine(request)
    runs = engine.db.get_latest_source_runs()
    last_sync = engine.last_sync_at or (max((r.ran_at for r in runs), default=None))
    return {
        "status": "ok",
        "is_refreshing": engine.is_refreshing,
        "total_items": engine.db.get_item_count(),
        "last_sync_at": last_sync,
        "refresh_interval_seconds": engine.settings.refresh_interval_seconds,
        "sources": [r.model_dump() for r in runs],
    }


@router.get("/items")
async def list_items(
    request: Request,
    source: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    q: str | None = Query(default=None),
    sort: str = Query(default="radar_score"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    engine = _get_engine(request)
    items, total = engine.db.query_items(
        source=source,
        domain=domain,
        stage=stage,
        tag=tag,
        q=q,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return {
        "items": [it.model_dump() for it in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/hotspots")
async def get_hotspots(request: Request) -> dict[str, Any]:
    engine = _get_engine(request)
    items = engine.db.get_all_recent_items(limit=350)
    return analyze_hotspots(items).model_dump()


@router.get("/anomalies")
async def get_anomalies(
    request: Request,
    limit: int = Query(default=4, ge=1, le=12),
) -> dict[str, Any]:
    engine = _get_engine(request)
    items = engine.db.get_all_recent_items(limit=350)
    anomalies = select_weekly_anomalies(items, limit=limit)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items": [it.model_dump() for it in anomalies],
    }


@router.get("/predictions")
async def list_predictions(request: Request) -> dict[str, Any]:
    engine = _get_engine(request)
    preds = engine.db.list_predictions()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    reviewed = [p for p in preds if p.status != "open"]
    hit_points = sum(1.0 if p.status == "hit" else (0.5 if p.status == "partial" else 0.0) for p in reviewed)
    hit_rate = round((hit_points / len(reviewed)) * 100, 1) if reviewed else None
    due_count = sum(1 for p in preds if p.status == "open" and p.due_date <= today)
    return {
        "items": [p.model_dump() for p in preds],
        "stats": {
            "total": len(preds),
            "open": sum(1 for p in preds if p.status == "open"),
            "reviewed": len(reviewed),
            "hit": sum(1 for p in preds if p.status == "hit"),
            "partial": sum(1 for p in preds if p.status == "partial"),
            "miss": sum(1 for p in preds if p.status == "miss"),
            "hit_rate": hit_rate,
            "due_count": due_count,
        },
    }


@router.post("/predictions")
async def create_prediction(request: Request, payload: PredictionCreate) -> dict[str, Any]:
    engine = _get_engine(request)
    created = engine.db.create_prediction(payload)
    return created.model_dump()


@router.patch("/predictions/{pred_id}")
async def update_prediction(request: Request, pred_id: int, payload: PredictionUpdate) -> dict[str, Any]:
    engine = _get_engine(request)
    updated = engine.db.update_prediction(pred_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Prediction not found")
    return updated.model_dump()


@router.delete("/predictions/{pred_id}")
async def delete_prediction(request: Request, pred_id: int) -> dict[str, Any]:
    engine = _get_engine(request)
    deleted = engine.db.delete_prediction(pred_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Prediction not found")
    return {"deleted": True, "id": pred_id}


@router.get("/trends")
async def get_trends(request: Request, limit: int = Query(default=160, ge=16, le=800)) -> dict[str, Any]:
    engine = _get_engine(request)
    rows = engine.db.get_snapshots(limit=limit)
    grouped: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for row in reversed(rows):
        ts = row["captured_at"]
        bucket = grouped.setdefault(ts, {"captured_at": ts, "domains": {}})
        bucket["domains"][row["domain"]] = {
            "item_count": row["item_count"],
            "avg_score": row["avg_score"],
            "top_tags": row["top_tags"],
        }
    return {"snapshots": list(grouped.values())}


@router.get("/brief")
async def get_brief(request: Request) -> dict[str, Any]:
    engine = _get_engine(request)
    brief = await engine.get_brief()
    return brief.model_dump()


@router.post("/refresh")
async def trigger_refresh(
    request: Request,
    sync: bool = Query(default=False),
) -> dict[str, Any]:
    engine = _get_engine(request)
    if sync:
        return await engine.refresh_all()
    if engine.is_refreshing:
        return {"status": "already_running", "is_refreshing": True}
    asyncio.create_task(engine.refresh_all())
    return {"status": "started", "is_refreshing": True}


@router.get("/stream")
async def event_stream(request: Request) -> StreamingResponse:
    engine = _get_engine(request)
    queue = engine.subscribe()

    async def generator():
        try:
            yield f"event: connected\ndata: {{\"is_refreshing\": {str(engine.is_refreshing).lower()}}}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            engine.unsubscribe(queue)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
