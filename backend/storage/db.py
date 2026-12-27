from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.models import (
    DomainStat,
    Prediction,
    PredictionCreate,
    PredictionUpdate,
    RadarItem,
    SourceRun,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compute_due_date(timeframe: str, explicit_due: str | None = None) -> str:
    if explicit_due and explicit_due.strip():
        return explicit_due.strip()
    days_map = {
        "2周": 14,
        "1个月": 30,
        "3个月": 90,
        "6个月": 180,
        "1年": 365,
    }
    days = days_map.get(timeframe, 90)
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d")


class RadarDatabase:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS items (
                        id TEXT PRIMARY KEY,
                        source TEXT NOT NULL,
                        external_id TEXT NOT NULL,
                        title TEXT NOT NULL,
                        url TEXT NOT NULL,
                        description TEXT DEFAULT '',
                        author TEXT DEFAULT '',
                        language TEXT,
                        published_at TEXT NOT NULL,
                        fetched_at TEXT NOT NULL,
                        first_seen_at TEXT NOT NULL,
                        raw_metrics_json TEXT NOT NULL DEFAULT '{}',
                        tags_json TEXT NOT NULL DEFAULT '[]',
                        domain TEXT NOT NULL,
                        radar_score REAL NOT NULL DEFAULT 0.0,
                        velocity_score REAL NOT NULL DEFAULT 0.0,
                        reuse_score REAL NOT NULL DEFAULT 0.0,
                        anomaly_score REAL NOT NULL DEFAULT 0.0,
                        signal_stage TEXT NOT NULL DEFAULT 'opensource',
                        anomaly_reason TEXT NOT NULL DEFAULT '',
                        extra_json TEXT NOT NULL DEFAULT '{}'
                    );

                    CREATE INDEX IF NOT EXISTS idx_items_source ON items(source);
                    CREATE INDEX IF NOT EXISTS idx_items_domain ON items(domain);
                    CREATE INDEX IF NOT EXISTS idx_items_score ON items(radar_score DESC);
                    CREATE INDEX IF NOT EXISTS idx_items_velocity ON items(velocity_score DESC);
                    CREATE INDEX IF NOT EXISTS idx_items_published ON items(published_at DESC);

                    CREATE TABLE IF NOT EXISTS snapshots (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        captured_at TEXT NOT NULL,
                        domain TEXT NOT NULL,
                        item_count INTEGER NOT NULL,
                        avg_score REAL NOT NULL,
                        top_tags_json TEXT NOT NULL DEFAULT '[]'
                    );

                    CREATE INDEX IF NOT EXISTS idx_snapshots_captured ON snapshots(captured_at DESC);

                    CREATE TABLE IF NOT EXISTS source_runs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source TEXT NOT NULL,
                        status TEXT NOT NULL,
                        items_fetched INTEGER NOT NULL DEFAULT 0,
                        duration_ms INTEGER NOT NULL DEFAULT 0,
                        error TEXT,
                        ran_at TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_source_runs_source ON source_runs(source, id DESC);

                    CREATE TABLE IF NOT EXISTS predictions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        title TEXT NOT NULL,
                        thesis TEXT NOT NULL,
                        timeframe TEXT NOT NULL DEFAULT '3个月',
                        due_date TEXT NOT NULL,
                        confidence INTEGER NOT NULL DEFAULT 70,
                        status TEXT NOT NULL DEFAULT 'open',
                        review_notes TEXT NOT NULL DEFAULT '',
                        linked_item_id TEXT,
                        linked_item_title TEXT NOT NULL DEFAULT '',
                        linked_item_url TEXT NOT NULL DEFAULT '',
                        signal_reason TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL,
                        reviewed_at TEXT
                    );

                    CREATE INDEX IF NOT EXISTS idx_predictions_status ON predictions(status, created_at DESC);
                    """
                )

                # Safe schema migration for existing DBs created before v2 columns
                existing_cols = {
                    row["name"]
                    for row in conn.execute("PRAGMA table_info(items)").fetchall()
                }
                migrations = [
                    ("reuse_score", "ALTER TABLE items ADD COLUMN reuse_score REAL NOT NULL DEFAULT 0.0"),
                    ("anomaly_score", "ALTER TABLE items ADD COLUMN anomaly_score REAL NOT NULL DEFAULT 0.0"),
                    ("signal_stage", "ALTER TABLE items ADD COLUMN signal_stage TEXT NOT NULL DEFAULT 'opensource'"),
                    ("anomaly_reason", "ALTER TABLE items ADD COLUMN anomaly_reason TEXT NOT NULL DEFAULT ''"),
                ]
                for col, sql in migrations:
                    if col not in existing_cols:
                        conn.execute(sql)

                conn.execute("CREATE INDEX IF NOT EXISTS idx_items_stage ON items(signal_stage);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_items_reuse ON items(reuse_score DESC);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_items_anomaly ON items(anomaly_score DESC);")
                conn.commit()
            finally:
                conn.close()

    def _row_to_item(self, row: sqlite3.Row) -> RadarItem:
        keys = row.keys()
        return RadarItem(
            id=row["id"],
            source=row["source"],
            external_id=row["external_id"],
            title=row["title"],
            url=row["url"],
            description=row["description"] or "",
            author=row["author"] or "",
            language=row["language"],
            published_at=row["published_at"],
            fetched_at=row["fetched_at"],
            raw_metrics=json.loads(row["raw_metrics_json"] or "{}"),
            tags=json.loads(row["tags_json"] or "[]"),
            domain=row["domain"],
            radar_score=float(row["radar_score"]),
            velocity_score=float(row["velocity_score"]),
            reuse_score=float(row["reuse_score"]) if "reuse_score" in keys else 0.0,
            anomaly_score=float(row["anomaly_score"]) if "anomaly_score" in keys else 0.0,
            signal_stage=row["signal_stage"] if "signal_stage" in keys and row["signal_stage"] else "opensource",
            anomaly_reason=row["anomaly_reason"] if "anomaly_reason" in keys and row["anomaly_reason"] else "",
            extra=json.loads(row["extra_json"] or "{}"),
        )

    def _row_to_prediction(self, row: sqlite3.Row) -> Prediction:
        return Prediction(
            id=int(row["id"]),
            title=row["title"],
            thesis=row["thesis"],
            timeframe=row["timeframe"],
            due_date=row["due_date"],
            confidence=int(row["confidence"]),
            status=row["status"],
            review_notes=row["review_notes"] or "",
            linked_item_id=row["linked_item_id"],
            linked_item_title=row["linked_item_title"] or "",
            linked_item_url=row["linked_item_url"] or "",
            signal_reason=row["signal_reason"] or "",
            created_at=row["created_at"],
            reviewed_at=row["reviewed_at"],
        )

    def upsert_items(self, items: list[RadarItem]) -> int:
        if not items:
            return 0
        now = _utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                rows = [
                    (
                        item.id,
                        item.source,
                        item.external_id,
                        item.title,
                        item.url,
                        item.description,
                        item.author,
                        item.language,
                        item.published_at,
                        item.fetched_at,
                        now,
                        json.dumps(item.raw_metrics, ensure_ascii=False),
                        json.dumps(item.tags, ensure_ascii=False),
                        item.domain,
                        item.radar_score,
                        item.velocity_score,
                        item.reuse_score,
                        item.anomaly_score,
                        item.signal_stage,
                        item.anomaly_reason,
                        json.dumps(item.extra, ensure_ascii=False),
                    )
                    for item in items
                ]
                conn.executemany(
                    """
                    INSERT INTO items (
                        id, source, external_id, title, url, description, author,
                        language, published_at, fetched_at, first_seen_at,
                        raw_metrics_json, tags_json, domain, radar_score, velocity_score,
                        reuse_score, anomaly_score, signal_stage, anomaly_reason, extra_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        title = excluded.title,
                        url = excluded.url,
                        description = excluded.description,
                        author = excluded.author,
                        language = excluded.language,
                        published_at = excluded.published_at,
                        fetched_at = excluded.fetched_at,
                        raw_metrics_json = excluded.raw_metrics_json,
                        tags_json = excluded.tags_json,
                        domain = excluded.domain,
                        radar_score = excluded.radar_score,
                        velocity_score = excluded.velocity_score,
                        reuse_score = excluded.reuse_score,
                        anomaly_score = excluded.anomaly_score,
                        signal_stage = excluded.signal_stage,
                        anomaly_reason = excluded.anomaly_reason,
                        extra_json = excluded.extra_json
                    """,
                    rows,
                )
                conn.commit()
                return len(rows)
            finally:
                conn.close()

    def record_source_run(self, run: SourceRun) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO source_runs (source, status, items_fetched, duration_ms, error, ran_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run.source,
                        run.status,
                        run.items_fetched,
                        run.duration_ms,
                        run.error,
                        run.ran_at,
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def save_snapshot(self, captured_at: str, domain_stats: list[DomainStat]) -> None:
        if not domain_stats:
            return
        with self._lock:
            conn = self._connect()
            try:
                rows = [
                    (
                        captured_at,
                        stat.domain,
                        stat.count,
                        stat.avg_score,
                        json.dumps(stat.top_tags, ensure_ascii=False),
                    )
                    for stat in domain_stats
                ]
                conn.executemany(
                    """
                    INSERT INTO snapshots (captured_at, domain, item_count, avg_score, top_tags_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    rows,
                )
                conn.commit()
            finally:
                conn.close()

    def query_items(
        self,
        source: str | None = None,
        domain: str | None = None,
        stage: str | None = None,
        tag: str | None = None,
        q: str | None = None,
        sort: str = "radar_score",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RadarItem], int]:
        sort_column = {
            "radar_score": "radar_score DESC, published_at DESC",
            "velocity_score": "velocity_score DESC, radar_score DESC",
            "reuse_score": "reuse_score DESC, radar_score DESC",
            "anomaly_score": "anomaly_score DESC, radar_score DESC",
            "published_at": "published_at DESC, radar_score DESC",
        }.get(sort, "radar_score DESC, published_at DESC")

        clauses: list[str] = []
        params: list[Any] = []

        if source and source != "all":
            clauses.append("source = ?")
            params.append(source)
        if domain and domain != "all":
            clauses.append("domain = ?")
            params.append(domain)
        if stage and stage != "all":
            clauses.append("signal_stage = ?")
            params.append(stage)
        if tag:
            clauses.append("LOWER(tags_json) LIKE ?")
            params.append(f'%"{tag.lower()}"%')
        if q:
            like = f"%{q.lower()}%"
            clauses.append("(LOWER(title) LIKE ? OR LOWER(description) LIKE ? OR LOWER(tags_json) LIKE ? OR LOWER(author) LIKE ?)")
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        safe_limit = max(1, min(limit, 200))
        safe_offset = max(0, offset)

        with self._lock:
            conn = self._connect()
            try:
                total = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM items {where_sql}", params
                ).fetchone()["cnt"]
                rows = conn.execute(
                    f"""
                    SELECT * FROM items
                    {where_sql}
                    ORDER BY {sort_column}
                    LIMIT ? OFFSET ?
                    """,
                    [*params, safe_limit, safe_offset],
                ).fetchall()
                return [self._row_to_item(r) for r in rows], int(total)
            finally:
                conn.close()

    def get_all_recent_items(self, limit: int = 350) -> list[RadarItem]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT * FROM items
                    ORDER BY fetched_at DESC, radar_score DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return [self._row_to_item(r) for r in rows]
            finally:
                conn.close()

    def get_latest_source_runs(self) -> list[SourceRun]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT r.source, r.status, r.items_fetched, r.duration_ms, r.error, r.ran_at
                    FROM source_runs r
                    INNER JOIN (
                        SELECT source, MAX(id) AS max_id
                        FROM source_runs
                        GROUP BY source
                    ) latest ON r.id = latest.max_id
                    ORDER BY r.source ASC
                    """
                ).fetchall()
                return [
                    SourceRun(
                        source=row["source"],
                        status=row["status"],
                        items_fetched=int(row["items_fetched"]),
                        duration_ms=int(row["duration_ms"]),
                        error=row["error"],
                        ran_at=row["ran_at"],
                    )
                    for row in rows
                ]
            finally:
                conn.close()

    def get_snapshots(self, limit: int = 120) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT captured_at, domain, item_count, avg_score, top_tags_json
                    FROM snapshots
                    ORDER BY captured_at DESC, id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return [
                    {
                        "captured_at": row["captured_at"],
                        "domain": row["domain"],
                        "item_count": int(row["item_count"]),
                        "avg_score": float(row["avg_score"]),
                        "top_tags": json.loads(row["top_tags_json"] or "[]"),
                    }
                    for row in rows
                ]
            finally:
                conn.close()

    def get_item_count(self) -> int:
        with self._lock:
            conn = self._connect()
            try:
                return int(conn.execute("SELECT COUNT(*) AS cnt FROM items").fetchone()["cnt"])
            finally:
                conn.close()

    # --- Predictions & Review Journal ---

    def list_predictions(self) -> list[Prediction]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT * FROM predictions
                    ORDER BY
                        CASE WHEN status = 'open' THEN 0 ELSE 1 END,
                        due_date ASC,
                        id DESC
                    """
                ).fetchall()
                return [self._row_to_prediction(r) for r in rows]
            finally:
                conn.close()

    def create_prediction(self, data: PredictionCreate) -> Prediction:
        now = _utc_now_iso()
        due_date = _compute_due_date(data.timeframe, data.due_date)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO predictions (
                        title, thesis, timeframe, due_date, confidence, status,
                        review_notes, linked_item_id, linked_item_title,
                        linked_item_url, signal_reason, created_at
                    ) VALUES (?, ?, ?, ?, ?, 'open', '', ?, ?, ?, ?, ?)
                    """,
                    (
                        data.title.strip(),
                        data.thesis.strip(),
                        data.timeframe.strip() or "3个月",
                        due_date,
                        int(data.confidence),
                        data.linked_item_id,
                        data.linked_item_title.strip(),
                        data.linked_item_url.strip(),
                        data.signal_reason.strip(),
                        now,
                    ),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM predictions WHERE id = ?", (cur.lastrowid,)).fetchone()
                return self._row_to_prediction(row)
            finally:
                conn.close()

    def update_prediction(self, pred_id: int, patch: PredictionUpdate) -> Prediction | None:
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute("SELECT * FROM predictions WHERE id = ?", (pred_id,)).fetchone()
                if not existing:
                    return None
                new_status = patch.status or existing["status"]
                new_notes = patch.review_notes if patch.review_notes is not None else existing["review_notes"]
                new_conf = patch.confidence if patch.confidence is not None else existing["confidence"]
                new_thesis = patch.thesis if patch.thesis is not None else existing["thesis"]
                reviewed_at = existing["reviewed_at"]
                if patch.status and patch.status != "open":
                    reviewed_at = _utc_now_iso()
                elif patch.status == "open":
                    reviewed_at = None

                conn.execute(
                    """
                    UPDATE predictions
                    SET status = ?, review_notes = ?, confidence = ?, thesis = ?, reviewed_at = ?
                    WHERE id = ?
                    """,
                    (new_status, new_notes, int(new_conf), new_thesis, reviewed_at, pred_id),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM predictions WHERE id = ?", (pred_id,)).fetchone()
                return self._row_to_prediction(row)
            finally:
                conn.close()

    def delete_prediction(self, pred_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM predictions WHERE id = ?", (pred_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()
