from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone

import httpx

from backend.collectors.base import BaseCollector
from backend.models import RadarItem

_CS_AI_KEYWORDS = re.compile(
    r"\b("
    r"ai|llm|llms|gpt|claude|gemini|deepseek|qwen|llama|mistral|openai|anthropic|"
    r"transformer|diffusion|neural|machine learning|deep learning|reinforcement learning|"
    r"rag|agent|agents|mcp|fine-tun\w*|inference|cuda|gpu|tpu|vllm|ollama|onnx|pytorch|jax|"
    r"benchmark|reasoning|multimodal|embedding|vector|token|open[- ]weights|coding|"
    r"rust|zig|golang|python|typescript|c\+\+|wasm|webassembly|compiler|kernel|linux|ebpf|"
    r"database|postgres|sqlite|duckdb|redis|kafka|kubernetes|docker|distributed|"
    r"security|crypto\w*|zero[- ]knowledge|zk|vulnerabilit\w*|exploit|sandbox|"
    r"algorithm|paper|arxiv|open[- ]source|github|git|cpu|memory|browser|robotics"
    r")\b",
    re.IGNORECASE,
)


class HackerNewsCollector(BaseCollector):
    source_name = "hackernews"
    TOP_STORIES_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
    ITEM_URL_TEMPLATE = "https://hacker-news.firebaseio.com/v0/item/{item_id}.json"

    def __init__(self, top_n: int = 60, concurrency: int = 12) -> None:
        self.top_n = top_n
        self.concurrency = concurrency

    def _is_relevant(self, title: str, url: str) -> bool:
        combined = f"{title} {url}"
        if any(host in url.lower() for host in ("github.com", "arxiv.org", "huggingface.co")):
            return True
        return bool(_CS_AI_KEYWORDS.search(combined))

    async def _fetch_story(
        self, client: httpx.AsyncClient, sem: asyncio.Semaphore, item_id: int
    ) -> dict | None:
        async with sem:
            try:
                resp = await client.get(
                    self.ITEM_URL_TEMPLATE.format(item_id=item_id),
                    timeout=8.0,
                )
                if resp.status_code != 200:
                    return None
                data = resp.json()
                return data if isinstance(data, dict) else None
            except Exception:
                return None

    async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]:
        now_iso = datetime.now(timezone.utc).isoformat()
        resp = await client.get(self.TOP_STORIES_URL, timeout=10.0)
        resp.raise_for_status()
        ids = resp.json()[: self.top_n]

        sem = asyncio.Semaphore(self.concurrency)
        stories = await asyncio.gather(*(self._fetch_story(client, sem, int(i)) for i in ids))

        items: list[RadarItem] = []
        for story in stories:
            if not story or story.get("type") != "story" or story.get("deleted") or story.get("dead"):
                continue
            title = (story.get("title") or "").strip()
            if not title:
                continue
            hn_id = str(story["id"])
            hn_url = f"https://news.ycombinator.com/item?id={hn_id}"
            url = (story.get("url") or "").strip() or hn_url

            if not self._is_relevant(title, url):
                continue

            ts = story.get("time")
            published_at = (
                datetime.fromtimestamp(int(ts), tz=timezone.utc).isoformat()
                if ts
                else now_iso
            )
            points = int(story.get("score") or 0)
            comments = int(story.get("descendants") or 0)

            items.append(
                RadarItem(
                    id=f"hackernews:{hn_id}",
                    source="hackernews",
                    external_id=hn_id,
                    title=title,
                    url=url,
                    description=(story.get("text") or "").strip()[:360] or f"Hacker News discussion · {points} points · {comments} comments",
                    author=str(story.get("by") or ""),
                    published_at=published_at,
                    fetched_at=now_iso,
                    raw_metrics={
                        "points": points,
                        "comments": comments,
                    },
                    extra={
                        "hn_url": hn_url,
                    },
                )
            )

        return items
