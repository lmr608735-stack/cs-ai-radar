from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from backend.analyzer.scoring import analyze_hotspots, score_item
from backend.analyzer.taxonomy import classify_and_tag
from backend.collectors.arxiv import parse_arxiv_feed
from backend.main import create_app
from backend.models import RadarItem, SourceRun
from backend.storage.db import RadarDatabase


def _make_item(
    source: str,
    external_id: str,
    title: str,
    description: str,
    metrics: dict,
    hours_ago: float = 4.0,
    language: str | None = None,
    extra: dict | None = None,
) -> RadarItem:
    now = datetime.now(timezone.utc)
    ts = (now - timedelta(hours=hours_ago)).isoformat()
    return RadarItem(
        id=f"{source}:{external_id}",
        source=source,  # type: ignore[arg-type]
        external_id=external_id,
        title=title,
        url=f"https://example.com/{source}/{external_id}",
        description=description,
        author="tester",
        language=language,
        published_at=ts,
        fetched_at=now.isoformat(),
        raw_metrics=metrics,
        extra=extra or {},
    )


def test_taxonomy_classification_and_tags() -> None:
    gh_agent = classify_and_tag(
        _make_item(
            "github",
            "org/mcp-agent",
            "org/mcp-agent",
            "Open-source multi-agent LLM orchestration using MCP and RAG",
            {"stars": 1200, "forks": 150, "stars_per_day": 120},
            language="Python",
            extra={"topics": ["llm", "agent", "mcp"]},
        )
    )
    assert gh_agent.domain == "LLM & Agents"
    assert "Agent" in gh_agent.tags
    assert "MCP" in gh_agent.tags

    hn_db = classify_and_tag(
        _make_item(
            "hackernews",
            "12345",
            "Deep dive into distributed consensus in Postgres and SQLite with Rust",
            "Benchmarking Raft replication",
            {"points": 420, "comments": 180},
        )
    )
    assert hn_db.domain == "Systems & Distributed"
    assert "Database" in hn_db.tags
    assert "Rust" in hn_db.tags

    arxiv_vision = classify_and_tag(
        _make_item(
            "arxiv",
            "2601.00001",
            "Real-Time Diffusion Video Generation with Multimodal Control",
            "Code at https://github.com/example/video-diff",
            {"category_count": 2, "has_code": 1},
            extra={"categories": ["cs.CV", "cs.AI"], "has_code": True},
        )
    )
    assert arxiv_vision.domain == "Multimodal & Vision"
    assert "Diffusion" in arxiv_vision.tags


def test_scoring_bounds_velocity_and_resonance() -> None:
    now = datetime.now(timezone.utc)
    fast_gh = score_item(
        classify_and_tag(
            _make_item(
                "github",
                "a/fast-llm",
                "a/fast-llm",
                "Blazing fast LLM inference agent framework",
                {"stars": 4000, "forks": 500, "stars_per_day": 450},
                hours_ago=6,
            )
        ),
        now=now,
    )
    slow_gh = score_item(
        classify_and_tag(
            _make_item(
                "github",
                "a/old-tool",
                "a/old-tool",
                "Small CLI helper",
                {"stars": 120, "forks": 8, "stars_per_day": 2},
                hours_ago=240,
            )
        ),
        now=now,
    )
    hn_llm = score_item(
        classify_and_tag(
            _make_item(
                "hackernews",
                "999",
                "Show HN: Lightweight LLM inference engine in Rust",
                "Discussion about LLM agents and quantization",
                {"points": 310, "comments": 140},
                hours_ago=3,
            )
        ),
        now=now,
    )

    for it in (fast_gh, slow_gh, hn_llm):
        assert 0.0 <= it.radar_score <= 100.0
        assert 0.0 <= it.velocity_score <= 100.0

    assert fast_gh.velocity_score > slow_gh.velocity_score
    assert fast_gh.radar_score > slow_gh.radar_score

    hotspots = analyze_hotspots([fast_gh, slow_gh, hn_llm])
    assert hotspots.total_items == 3
    resonant_tags = {t.tag for t in hotspots.resonant_topics}
    assert "LLM" in resonant_tags
    assert "Agent" in resonant_tags


def test_arxiv_xml_parsing() -> None:
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2612.01234v2</id>
        <published>2026-12-20T12:00:00Z</published>
        <title>Scaling Reasoning
          Agents with Verification</title>
        <summary>We release open-source code at https://github.com/test/reasoning-agent for reproducibility.</summary>
        <author><name>Alice Smith</name></author>
        <author><name>Bob Lee</name></author>
        <author><name>Carol Wu</name></author>
        <author><name>Dave Kim</name></author>
        <arxiv:primary_category term="cs.AI" />
        <category term="cs.AI" />
        <category term="cs.LG" />
        <link title="pdf" href="https://arxiv.org/pdf/2612.01234v2" rel="related" type="application/pdf" />
      </entry>
    </feed>
    """
    items = parse_arxiv_feed(sample_xml)
    assert len(items) == 1
    paper = items[0]
    assert paper.id == "arxiv:2612.01234"
    assert paper.title == "Scaling Reasoning Agents with Verification"
    assert "et al." in paper.author
    assert paper.extra["has_code"] is True
    assert paper.extra["pdf_url"] == "https://arxiv.org/pdf/2612.01234v2"


def test_database_upsert_dedup_query_and_snapshots(tmp_path) -> None:
    db = RadarDatabase(tmp_path / "test_radar.db")
    it1 = score_item(classify_and_tag(_make_item("github", "foo/bar", "foo/bar", "LLM agent", {"stars": 100, "forks": 10, "stars_per_day": 10})))
    it1_updated = it1.model_copy(update={"raw_metrics": {"stars": 250, "forks": 20, "stars_per_day": 25}, "radar_score": 88.0})
    it2 = score_item(classify_and_tag(_make_item("hackernews", "1", "Rust compiler optimization", "LLVM talk", {"points": 200, "comments": 50})))

    db.upsert_items([it1, it2])
    db.upsert_items([it1_updated])
    assert db.get_item_count() == 2

    rows, total = db.query_items(source="github")
    assert total == 1
    assert rows[0].raw_metrics["stars"] == 250
    assert rows[0].radar_score == 88.0

    hs = analyze_hotspots(db.get_all_recent_items())
    db.save_snapshot(datetime.now(timezone.utc).isoformat(), hs.domains)
    snaps = db.get_snapshots(limit=10)
    assert len(snaps) == 8

    db.record_source_run(SourceRun(source="github", status="ok", items_fetched=1, duration_ms=120, ran_at=datetime.now(timezone.utc).isoformat()))
    latest = db.get_latest_source_runs()
    assert len(latest) == 1
    assert latest[0].source == "github"


def test_api_endpoints(tmp_path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db", start_scheduler=False)
    engine = app.state.engine
    sample_items = [
        score_item(classify_and_tag(_make_item("github", "x/y", "x/y", "LLM agent runtime in Rust", {"stars": 900, "forks": 90, "stars_per_day": 90}, language="Rust"))),
        score_item(classify_and_tag(_make_item("hackernews", "42", "Why Rust and LLM agents pair well", "Systems & AI", {"points": 240, "comments": 80}))),
    ]
    engine.db.upsert_items(sample_items)
    engine.db.record_source_run(
        SourceRun(source="github", status="ok", items_fetched=1, duration_ms=100, ran_at=datetime.now(timezone.utc).isoformat())
    )

    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["total_items"] == 2

        r_items = client.get("/api/items?limit=10")
        assert r_items.status_code == 200
        assert r_items.json()["total"] == 2

        r_hot = client.get("/api/hotspots")
        assert r_hot.status_code == 200
        assert len(r_hot.json()["domains"]) == 8
        assert len(r_hot.json()["topics"]) > 0

        r_brief = client.get("/api/brief")
        assert r_brief.status_code == 200
        brief_data = r_brief.json()
        assert brief_data["mode"] == "heuristic"
        assert brief_data["headline"]
        assert len(brief_data["highlights"]) > 0

        r_anom = client.get("/api/anomalies?limit=3")
        assert r_anom.status_code == 200
        assert len(r_anom.json()["items"]) == 2

        # Prediction CRUD + Review hit-rate flow
        r_create = client.post(
            "/api/predictions",
            json={
                "title": "Rust LLM runtime adoption",
                "thesis": "Will exceed 2000 forks within 3 months due to high ecosystem reuse",
                "timeframe": "3个月",
                "confidence": 75,
                "linked_item_id": "github:x/y",
                "linked_item_title": "x/y",
            },
        )
        assert r_create.status_code == 200
        pred_id = r_create.json()["id"]

        r_patch = client.patch(
            f"/api/predictions/{pred_id}",
            json={"status": "hit", "review_notes": "Confirmed: adopted by 3 major frameworks"},
        )
        assert r_patch.status_code == 200
        assert r_patch.json()["status"] == "hit"

        r_list = client.get("/api/predictions")
        assert r_list.status_code == 200
        assert r_list.json()["stats"]["hit_rate"] == 100.0

        r_del = client.delete(f"/api/predictions/{pred_id}")
        assert r_del.status_code == 200
        assert r_del.json()["deleted"] is True


def test_reuse_score_penalizes_demo_and_rewards_infra() -> None:
    now = datetime.now(timezone.utc)
    infra_repo = score_item(
        classify_and_tag(
            _make_item(
                "github",
                "org/fast-mcp-runtime",
                "org/fast-mcp-runtime",
                "High-performance MCP agent runtime SDK and framework",
                {
                    "stars": 1200,
                    "forks": 310,
                    "open_issues": 45,
                    "stars_per_day": 120,
                    "forks_per_day": 31.0,
                    "fork_ratio": 0.258,
                    "age_days": 10.0,
                },
                extra={"is_infra_tool": True, "is_demo_like": False},
            )
        ),
        now=now,
    )
    demo_repo = score_item(
        classify_and_tag(
            _make_item(
                "github",
                "user/awesome-ai-demos",
                "user/awesome-ai-demos",
                "Awesome curated list of AI demo tutorials and cheatsheet",
                {
                    "stars": 2500,
                    "forks": 60,
                    "open_issues": 2,
                    "stars_per_day": 250,
                    "forks_per_day": 6.0,
                    "fork_ratio": 0.024,
                    "age_days": 10.0,
                },
                extra={"is_infra_tool": False, "is_demo_like": True},
            )
        ),
        now=now,
    )
    assert infra_repo.reuse_score > demo_repo.reuse_score + 30
    assert infra_repo.anomaly_score > demo_repo.anomaly_score

