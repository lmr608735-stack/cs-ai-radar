from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import httpx

from backend.collectors.base import BaseCollector
from backend.models import RadarItem

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

_BENCHMARK_RE = re.compile(
    r"\b(benchmark|eval\w*|leaderboard|arena|swe[- ]bench|arc[- ]agi|dataset|metric|suite)\b",
    re.IGNORECASE,
)
_METHOD_RE = re.compile(
    r"\b(architecture|paradigm|scaling law|test[- ]time|world model|training[- ]free|"
    r"linear attention|state space|mamba|speculative|verifier|reward model|synthetic data)\b",
    re.IGNORECASE,
)


def _clean_ws(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def parse_arxiv_feed(xml_text: str, fetched_at: str | None = None) -> list[RadarItem]:
    now_iso = fetched_at or datetime.now(timezone.utc).isoformat()
    root = ET.fromstring(xml_text)
    items: list[RadarItem] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        raw_id = _clean_ws(entry.findtext("atom:id", default="", namespaces=ATOM_NS))
        if not raw_id:
            continue
        arxiv_id = raw_id.rsplit("/", 1)[-1]
        base_id = re.sub(r"v\d+$", "", arxiv_id)

        title = _clean_ws(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
        summary = _clean_ws(entry.findtext("atom:summary", default="", namespaces=ATOM_NS))
        if not title:
            continue

        published = _clean_ws(entry.findtext("atom:published", default="", namespaces=ATOM_NS)) or now_iso
        author_names = [
            _clean_ws(a.findtext("atom:name", default="", namespaces=ATOM_NS))
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        author_names = [n for n in author_names if n]
        if len(author_names) > 3:
            author_str = f"{', '.join(author_names[:3])} et al."
        else:
            author_str = ", ".join(author_names)

        categories: list[str] = []
        for cat in entry.findall("atom:category", ATOM_NS):
            term = cat.attrib.get("term")
            if term and term not in categories:
                categories.append(term)
        primary_cat_el = entry.find("arxiv:primary_category", ATOM_NS)
        primary_cat = primary_cat_el.attrib.get("term") if primary_cat_el is not None else (categories[0] if categories else "")

        pdf_url = ""
        for link in entry.findall("atom:link", ATOM_NS):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "")
                break

        combined = f"{title} {summary}"
        has_code = bool(re.search(r"github\.com|gitlab\.com|huggingface\.co", summary, re.IGNORECASE))
        is_benchmark = bool(_BENCHMARK_RE.search(combined))
        is_new_method = bool(_METHOD_RE.search(combined))

        items.append(
            RadarItem(
                id=f"arxiv:{base_id}",
                source="arxiv",
                external_id=base_id,
                title=title,
                url=raw_id,
                description=summary[:500] + ("..." if len(summary) > 500 else ""),
                author=author_str,
                published_at=published,
                fetched_at=now_iso,
                signal_stage="upstream",
                raw_metrics={
                    "category_count": len(categories),
                    "author_count": len(author_names),
                    "has_code": int(has_code),
                    "is_benchmark": int(is_benchmark),
                    "is_new_method": int(is_new_method),
                },
                tags=categories[:4],
                extra={
                    "categories": categories,
                    "primary_category": primary_cat,
                    "pdf_url": pdf_url,
                    "has_code": has_code,
                    "is_benchmark": is_benchmark,
                    "is_new_method": is_new_method,
                    "versioned_id": arxiv_id,
                },
            )
        )

    return items


class ArxivCollector(BaseCollector):
    source_name = "arxiv"
    QUERY_URL = (
        "https://export.arxiv.org/api/query"
        "?search_query=cat:cs.AI+OR+cat:cs.LG+OR+cat:cs.CL+OR+cat:cs.CV"
        "+OR+cat:cs.SE+OR+cat:cs.DC+OR+cat:cs.CR"
        "&sortBy=submittedDate&sortOrder=descending&max_results=35"
    )

    async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]:
        resp = await client.get(
            self.QUERY_URL,
            headers={"User-Agent": "cs-ai-radar/1.0"},
            timeout=20.0,
        )
        resp.raise_for_status()
        return parse_arxiv_feed(resp.text)
