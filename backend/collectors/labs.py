from __future__ import annotations

import asyncio
import email.utils
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import httpx

from backend.collectors.base import BaseCollector
from backend.models import RadarItem

_FRONTIER_PROVIDERS = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "google": "Google",
    "x-ai": "xAI",
    "deepseek": "DeepSeek",
    "mistralai": "Mistral",
    "qwen": "Qwen",
}


def _clean_html(text: str | None) -> str:
    if not text:
        return ""
    stripped = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", stripped).strip()


def _parse_rfc2822_or_iso(raw: str | None, fallback: str) -> str:
    if not raw:
        return fallback
    val = raw.strip()
    try:
        dt = email.utils.parsedate_to_datetime(val)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return fallback


def parse_rss_entries(xml_text: str, lab_name: str, source_prefix: str, limit: int = 6) -> list[RadarItem]:
    now_iso = datetime.now(timezone.utc).isoformat()
    root = ET.fromstring(xml_text)
    items: list[RadarItem] = []

    channel = root.find("channel")
    entries = channel.findall("item") if channel is not None else root.findall(".//item")

    for entry in entries[:limit]:
        title = _clean_html(entry.findtext("title"))
        link = _clean_html(entry.findtext("link"))
        if not title or not link:
            continue
        desc = _clean_html(entry.findtext("description"))
        pub_date = _parse_rfc2822_or_iso(entry.findtext("pubDate"), now_iso)
        guid = _clean_html(entry.findtext("guid")) or link
        ext_id = f"{source_prefix}:{re.sub(r'[^a-zA-Z0-9_-]+', '-', guid)[-48:]}"

        items.append(
            RadarItem(
                id=f"labs:{ext_id}",
                source="labs",
                external_id=ext_id,
                title=f"[{lab_name}] {title}",
                url=link,
                description=desc[:420] + ("..." if len(desc) > 420 else ""),
                author=lab_name,
                published_at=pub_date,
                fetched_at=now_iso,
                signal_stage="closed_lab",
                raw_metrics={"is_official_release": 1},
                tags=["Closed-Lab", lab_name],
                extra={
                    "lab": lab_name,
                    "kind": "lab_release",
                },
            )
        )
    return items


class LabsCollector(BaseCollector):
    """Collects closed-source lab launches, official research blogs, and live API pricing shifts."""

    source_name = "labs"
    OPENROUTER_URL = "https://openrouter.ai/api/v1/models"
    OPENAI_RSS = "https://openai.com/news/rss.xml"
    DEEPMIND_RSS = "https://deepmind.google/blog/rss.xml"

    async def _collect_openrouter_models(self, client: httpx.AsyncClient) -> list[RadarItem]:
        now_iso = datetime.now(timezone.utc).isoformat()
        resp = await client.get(
            self.OPENROUTER_URL,
            headers={"User-Agent": "cs-ai-radar/1.0"},
            timeout=10.0,
        )
        resp.raise_for_status()
        models = resp.json().get("data", [])

        frontier: list[dict] = []
        for m in models:
            mid = str(m.get("id") or "")
            provider = mid.split("/", 1)[0] if "/" in mid else ""
            if provider not in _FRONTIER_PROVIDERS:
                continue
            if ":free" in mid or ":extended" in mid:
                continue
            frontier.append(m)

        frontier.sort(key=lambda x: int(x.get("created") or 0), reverse=True)
        selected = frontier[:16]

        items: list[RadarItem] = []
        for m in selected:
            mid = str(m["id"])
            provider_key = mid.split("/", 1)[0]
            lab_name = _FRONTIER_PROVIDERS.get(provider_key, provider_key)
            name = str(m.get("name") or mid).strip()
            pricing = m.get("pricing") or {}
            try:
                in_per_m = round(float(pricing.get("prompt") or 0) * 1_000_000, 3)
            except (TypeError, ValueError):
                in_per_m = 0.0
            try:
                out_per_m = round(float(pricing.get("completion") or 0) * 1_000_000, 3)
            except (TypeError, ValueError):
                out_per_m = 0.0

            ctx = int(m.get("context_length") or 0)
            created_ts = int(m.get("created") or 0)
            published_at = (
                datetime.fromtimestamp(created_ts, tz=timezone.utc).isoformat()
                if created_ts > 0
                else now_iso
            )

            is_low_cost = 0 < in_per_m <= 1.0
            price_str = f"${in_per_m:g} / ${out_per_m:g} per 1M tokens" if (in_per_m > 0 or out_per_m > 0) else "Free / Preview pricing"
            ctx_str = f"{ctx // 1000}K ctx" if ctx >= 1000 else ""
            raw_desc = str(m.get("description") or "").strip()
            summary_prefix = f"API 定价 {price_str}" + (f" · {ctx_str}" if ctx_str else "")
            desc = f"{summary_prefix} — {raw_desc[:320]}" if raw_desc else summary_prefix

            tags = ["Closed-Lab", "API-Pricing", lab_name]
            if is_low_cost:
                tags.append("Low-Cost")
            if ctx >= 200_000:
                tags.append("Long-Context")

            items.append(
                RadarItem(
                    id=f"labs:model:{mid}",
                    source="labs",
                    external_id=f"model:{mid}",
                    title=name,
                    url=f"https://openrouter.ai/{mid}",
                    description=desc,
                    author=lab_name,
                    published_at=published_at,
                    fetched_at=now_iso,
                    signal_stage="closed_lab",
                    raw_metrics={
                        "input_price_per_m": in_per_m,
                        "output_price_per_m": out_per_m,
                        "context_length": ctx,
                        "is_low_cost": int(is_low_cost),
                    },
                    tags=tags[:6],
                    extra={
                        "lab": lab_name,
                        "kind": "model_pricing",
                        "model_id": mid,
                        "is_low_cost": is_low_cost,
                    },
                )
            )
        return items

    async def _collect_rss(
        self, client: httpx.AsyncClient, url: str, lab_name: str, prefix: str, limit: int = 6
    ) -> list[RadarItem]:
        resp = await client.get(url, headers={"User-Agent": "cs-ai-radar/1.0"}, timeout=8.0)
        resp.raise_for_status()
        return parse_rss_entries(resp.text, lab_name=lab_name, source_prefix=prefix, limit=limit)

    async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]:
        results = await asyncio.gather(
            self._collect_openrouter_models(client),
            self._collect_rss(client, self.OPENAI_RSS, "OpenAI", "openai", limit=6),
            self._collect_rss(client, self.DEEPMIND_RSS, "DeepMind", "deepmind", limit=6),
            return_exceptions=True,
        )
        items: list[RadarItem] = []
        errors: list[str] = []
        for res in results:
            if isinstance(res, Exception):
                errors.append(f"{type(res).__name__}: {res}")
            else:
                items.extend(res)
        if not items and errors:
            raise RuntimeError("; ".join(errors))
        return items
