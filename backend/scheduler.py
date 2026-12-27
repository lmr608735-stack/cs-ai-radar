from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.analyzer.scoring import analyze_hotspots, score_item
from backend.analyzer.summarizer import generate_brief
from backend.analyzer.taxonomy import classify_and_tag
from backend.collectors.arxiv import ArxivCollector
from backend.collectors.base import BaseCollector
from backend.collectors.github import GitHubCollector
from backend.collectors.hackernews import HackerNewsCollector
from backend.collectors.huggingface import HuggingFaceCollector
from backend.collectors.labs import LabsCollector
from backend.config import Settings
from backend.models import RadarBrief, RadarItem, SourceRun
from backend.storage.db import RadarDatabase

logger = logging.getLogger("cs_ai_radar.engine")


class RadarEngine:
    def __init__(self, db: RadarDatabase, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.collectors: list[BaseCollector] = [
            GitHubCollector(token=settings.github_token),
            HackerNewsCollector(),
            ArxivCollector(),
            HuggingFaceCollector(endpoint=settings.hf_endpoint),
            LabsCollector(),
        ]
        self._lock = asyncio.Lock()
        self.is_refreshing = False
        self.last_sync_at: str | None = None
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._loop_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._brief_cache: tuple[float, RadarBrief] | None = None

    def subscribe(self) -> asyncio.Queue[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=32)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[str]) -> None:
        self._subscribers.discard(q)

    def _broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        payload = f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        dead: list[asyncio.Queue[str]] = []
        for q in self._subscribers:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                dead.append(q)
        for q in dead:
            self._subscribers.discard(q)

    async def _run_collector(
        self, client: httpx.AsyncClient, collector: BaseCollector
    ) -> tuple[SourceRun, list[RadarItem]]:
        started = time.perf_counter()
        ran_at = datetime.now(timezone.utc).isoformat()
        try:
            items = await collector.collect(client)
            duration_ms = int((time.perf_counter() - started) * 1000)
            run = SourceRun(
                source=collector.source_name,
                status="ok",
                items_fetched=len(items),
                duration_ms=duration_ms,
                ran_at=ran_at,
            )
            self._broadcast("source_done", run.model_dump())
            return run, items
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            err_msg = f"{type(exc).__name__}: {exc}"
            logger.warning("Collector %s degraded: %s", collector.source_name, err_msg)
            run = SourceRun(
                source=collector.source_name,
                status="degraded",
                items_fetched=0,
                duration_ms=duration_ms,
                error=err_msg[:260],
                ran_at=ran_at,
            )
            self._broadcast("source_done", run.model_dump())
            return run, []

    async def refresh_all(self) -> dict[str, Any]:
        if self._lock.locked():
            return {"status": "already_running", "is_refreshing": True}

        async with self._lock:
            self.is_refreshing = True
            started_at = datetime.now(timezone.utc)
            self._broadcast("sync_started", {"started_at": started_at.isoformat()})
            try:
                async with httpx.AsyncClient(follow_redirects=True) as client:
                    results = await asyncio.gather(
                        *(self._run_collector(client, c) for c in self.collectors),
                        return_exceptions=False,
                    )

                all_items: list[RadarItem] = []
                runs: list[SourceRun] = []
                for run, items in results:
                    self.db.record_source_run(run)
                    runs.append(run)
                    all_items.extend(items)

                now = datetime.now(timezone.utc)
                processed = [score_item(classify_and_tag(it), now=now) for it in all_items]
                saved_count = self.db.upsert_items(processed)

                recent_items = self.db.get_all_recent_items(limit=350)
                hotspots = analyze_hotspots(recent_items)
                self.db.save_snapshot(now.isoformat(), hotspots.domains)

                self.last_sync_at = now.isoformat()
                self._brief_cache = None

                summary = {
                    "status": "completed",
                    "synced_at": self.last_sync_at,
                    "items_fetched": saved_count,
                    "total_items": self.db.get_item_count(),
                    "sources": [r.model_dump() for r in runs],
                }
                self._broadcast("sync_completed", summary)
                return summary
            finally:
                self.is_refreshing = False

    async def get_brief(self) -> RadarBrief:
        now_ts = time.monotonic()
        if self._brief_cache and (now_ts - self._brief_cache[0]) < 300:
            return self._brief_cache[1]
        items = self.db.get_all_recent_items(limit=300)
        hotspots = analyze_hotspots(items)
        brief = await generate_brief(items, hotspots, self.settings)
        self._brief_cache = (now_ts, brief)
        return brief

    async def _background_loop(self) -> None:
        # Run initial refresh shortly after startup.
        await asyncio.sleep(0.2)
        while not self._stop_event.is_set():
            try:
                await self.refresh_all()
            except Exception as exc:
                logger.exception("Background refresh failed: %s", exc)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.settings.refresh_interval_seconds,
                )
            except asyncio.TimeoutError:
                continue

    def start(self) -> None:
        if self._loop_task is None or self._loop_task.done():
            self._stop_event.clear()
            self._loop_task = asyncio.create_task(self._background_loop())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
