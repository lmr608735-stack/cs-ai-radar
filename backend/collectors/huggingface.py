from __future__ import annotations

import re
from datetime import datetime, timezone

import httpx

from backend.collectors.base import BaseCollector
from backend.models import RadarItem

_BENCHMARK_RE = re.compile(
    r"\b(benchmark|eval\w*|leaderboard|arena|swe[- ]bench|arc[- ]agi|dataset)\b",
    re.IGNORECASE,
)


class HuggingFaceCollector(BaseCollector):
    source_name = "huggingface"

    def __init__(self, endpoint: str = "https://huggingface.co", limit: int = 25) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.limit = limit

    async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]:
        now_iso = datetime.now(timezone.utc).isoformat()
        url = f"{self.endpoint}/api/daily_papers?limit={self.limit}"
        resp = await client.get(
            url,
            headers={"User-Agent": "cs-ai-radar/1.0"},
            timeout=6.0,
        )
        resp.raise_for_status()
        payload = resp.json()

        items: list[RadarItem] = []
        for entry in payload if isinstance(payload, list) else []:
            paper = entry.get("paper") or entry
            paper_id = str(paper.get("id") or "").strip()
            title = str(paper.get("title") or entry.get("title") or "").strip()
            if not paper_id or not title:
                continue

            summary = str(paper.get("summary") or entry.get("summary") or "").strip()
            upvotes = int(paper.get("upvotes") or entry.get("numComments") or 0)
            comments = int(entry.get("numComments") or 0)
            published = str(entry.get("publishedAt") or paper.get("publishedAt") or now_iso)
            authors_raw = paper.get("authors") or []
            author_names = [str(a.get("name") or "") for a in authors_raw if isinstance(a, dict) and a.get("name")]
            author_str = f"{', '.join(author_names[:3])} et al." if len(author_names) > 3 else ", ".join(author_names)
            github_repo = str(paper.get("githubRepo") or "").strip()
            is_benchmark = bool(_BENCHMARK_RE.search(f"{title} {summary}"))

            items.append(
                RadarItem(
                    id=f"huggingface:{paper_id}",
                    source="huggingface",
                    external_id=paper_id,
                    title=title,
                    url=f"https://huggingface.co/papers/{paper_id}",
                    description=summary[:500] + ("..." if len(summary) > 500 else ""),
                    author=author_str,
                    published_at=published,
                    fetched_at=now_iso,
                    signal_stage="upstream",
                    raw_metrics={
                        "upvotes": upvotes,
                        "comments": comments,
                        "has_code": int(bool(github_repo)),
                        "is_benchmark": int(is_benchmark),
                    },
                    extra={
                        "arxiv_url": f"https://arxiv.org/abs/{paper_id}",
                        "github_repo": github_repo,
                        "has_code": bool(github_repo),
                        "is_benchmark": is_benchmark,
                    },
                )
            )

        return items
