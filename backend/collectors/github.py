from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import httpx

from backend.collectors.base import BaseCollector
from backend.models import RadarItem

_INFRA_PATTERN = re.compile(
    r"\b(sdk|framework|runtime|engine|protocol|mcp|library|compiler|kernel|plugin|"
    r"driver|cli|binding|crate|package|inference|orchestrat\w*|server|database|"
    r"agent[- ]framework|vector|gateway|proxy|router|scheduler|sandbox|parser|lsp)\b",
    re.IGNORECASE,
)

_DEMO_PATTERN = re.compile(
    r"\b(awesome[- ]|curated list|collection of|cheatsheet|roadmap|interview|"
    r"tutorial|course|learn[- ]|demo[- ]only|toy[- ]|playground|books|slides|notes)\b",
    re.IGNORECASE,
)


class GitHubCollector(BaseCollector):
    source_name = "github"
    SEARCH_URL = "https://api.github.com/search/repositories"

    def __init__(self, token: str = "") -> None:
        self.token = token

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "cs-ai-radar/1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]:
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        created_since = (now - timedelta(days=14)).strftime("%Y-%m-%d")
        pushed_since = (now - timedelta(days=7)).strftime("%Y-%m-%d")

        # Keep strictly to 2 Search API requests per cycle for unauthenticated rate limits.
        queries = [
            {
                "q": f"created:>={created_since} llm OR agent OR ai OR rust",
                "sort": "stars",
                "order": "desc",
                "per_page": 25,
            },
            {
                "q": f"pushed:>={pushed_since} stars:>500 llm OR distributed OR compiler OR database OR security",
                "sort": "updated",
                "order": "desc",
                "per_page": 25,
            },
        ]

        dedup: dict[str, RadarItem] = {}
        headers = self._headers()

        for params in queries:
            resp = await client.get(self.SEARCH_URL, params=params, headers=headers, timeout=15.0)
            if resp.status_code in (403, 429):
                remaining = resp.headers.get("X-RateLimit-Remaining", "0")
                raise RuntimeError(f"GitHub API rate limit hit (HTTP {resp.status_code}, remaining={remaining})")
            resp.raise_for_status()
            payload = resp.json()

            for repo in payload.get("items", []):
                full_name = repo.get("full_name")
                if not full_name or full_name in dedup:
                    continue

                created_at = repo.get("created_at") or now_iso
                pushed_at = repo.get("pushed_at") or created_at
                try:
                    created_dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                    age_days = max(0.5, (now - created_dt).total_seconds() / 86400.0)
                except ValueError:
                    age_days = 7.0

                stars = int(repo.get("stargazers_count") or 0)
                forks = int(repo.get("forks_count") or 0)
                open_issues = int(repo.get("open_issues_count") or 0)
                stars_per_day = round(stars / age_days, 2)
                forks_per_day = round(forks / age_days, 2)
                fork_ratio = round(forks / max(stars, 1), 3)
                issue_ratio = round(open_issues / max(stars, 1), 3)
                topics = [str(t) for t in (repo.get("topics") or [])][:12]
                desc = (repo.get("description") or "").strip()
                text_for_type = f"{full_name} {desc} {' '.join(topics)}"

                is_infra_tool = bool(_INFRA_PATTERN.search(text_for_type))
                is_demo_like = bool(_DEMO_PATTERN.search(text_for_type)) and not is_infra_tool

                owner = repo.get("owner") or {}
                item = RadarItem(
                    id=f"github:{full_name}",
                    source="github",
                    external_id=full_name,
                    title=full_name,
                    url=repo.get("html_url") or f"https://github.com/{full_name}",
                    description=desc,
                    author=owner.get("login") or "",
                    language=repo.get("language"),
                    published_at=pushed_at,
                    fetched_at=now_iso,
                    signal_stage="opensource",
                    raw_metrics={
                        "stars": stars,
                        "forks": forks,
                        "open_issues": open_issues,
                        "stars_per_day": stars_per_day,
                        "forks_per_day": forks_per_day,
                        "fork_ratio": fork_ratio,
                        "issue_ratio": issue_ratio,
                        "age_days": round(age_days, 1),
                    },
                    tags=topics[:6],
                    extra={
                        "topics": topics,
                        "created_at": created_at,
                        "pushed_at": pushed_at,
                        "license": (repo.get("license") or {}).get("spdx_id"),
                        "is_infra_tool": is_infra_tool,
                        "is_demo_like": is_demo_like,
                    },
                )
                dedup[full_name] = item

        return list(dedup.values())
