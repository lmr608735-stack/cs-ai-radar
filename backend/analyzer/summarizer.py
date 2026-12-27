from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone

import httpx

from backend.config import Settings
from backend.models import HotspotsResponse, RadarBrief, RadarItem


def _build_heuristic_brief(items: list[RadarItem], hotspots: HotspotsResponse) -> RadarBrief:
    now_iso = datetime.now(timezone.utc).isoformat()
    if not items:
        return RadarBrief(
            generated_at=now_iso,
            mode="heuristic",
            headline="雷达正在初始化，等待首次多平台实时扫描",
            summary="点击右上角「立即扫描」或等待后台自动采集任务完成，系统将自动聚合 GitHub、Hacker News、arXiv 与 Hugging Face 的最新 CS & AI 信号。",
            highlights=["尚未采集到实时条目"],
        )

    active_domains = [d for d in hotspots.domains if d.count > 0]
    top_domain = active_domains[0] if active_domains else hotspots.domains[0]
    source_counts = Counter(it.source for it in items)

    top_resonant = hotspots.resonant_topics[0] if hotspots.resonant_topics else None
    top_topic = top_resonant or (hotspots.topics[0] if hotspots.topics else None)

    headline = (
        f"热点聚焦 {top_domain.domain}，「{top_topic.tag}」呈高动量趋势"
        if top_topic
        else f"当前 CS & AI 雷达核心热区：{top_domain.domain}"
    )

    gh_items = sorted([i for i in items if i.source == "github"], key=lambda x: (x.reuse_score, x.velocity_score), reverse=True)
    lab_items = sorted([i for i in items if i.source == "labs"], key=lambda x: x.anomaly_score, reverse=True)
    hn_items = sorted([i for i in items if i.source == "hackernews"], key=lambda x: x.radar_score, reverse=True)
    upstream_items = sorted([i for i in items if i.signal_stage == "upstream"], key=lambda x: x.anomaly_score, reverse=True)

    p1 = (
        f"本轮共追踪 {len(items)} 条全栈 CS & AI 信号"
        f"（GitHub {source_counts.get('github', 0)}、闭源/定价 {source_counts.get('labs', 0)}、"
        f"HN {source_counts.get('hackernews', 0)}、arXiv {source_counts.get('arxiv', 0)}、"
        f"Hugging Face {source_counts.get('huggingface', 0)}）。"
        f"核心热区聚焦 {top_domain.domain}（{top_domain.count} 条信号，均分 {top_domain.avg_score}）"
        + (f"，其次为 {active_domains[1].domain}（{active_domains[1].count} 条）。" if len(active_domains) > 1 else "。")
    )

    if hotspots.resonant_topics:
        resonant_names = "、".join(f"{t.tag}({len(t.sources)}平台)" for t in hotspots.resonant_topics[:5])
        p2 = f"跨平台共振方面，{resonant_names} 同时穿透论文、闭源动态与开源仓库，具备明确的中短期扩散趋势。"
    else:
        p2 = "当前样本中各平台话题分布相对独立，建议重点观察下方高复用项目与反常信号。"

    p3_parts: list[str] = []
    if gh_items:
        top_gh = gh_items[0]
        fr = float(top_gh.raw_metrics.get("fork_ratio") or 0) * 100
        p3_parts.append(f"生态复用榜首为 {top_gh.title}（Fork/Star {fr:.1f}%，复用分 {top_gh.reuse_score:.0f}）")
    if lab_items:
        p3_parts.append(f"闭源/成本侧关注 {lab_items[0].title}")
    if upstream_items:
        bench_cnt = sum(1 for u in upstream_items if u.extra.get("is_benchmark"))
        code_cnt = sum(1 for u in upstream_items if u.extra.get("has_code"))
        p3_parts.append(f"上游论文中含 {bench_cnt} 项新评测基准、{code_cnt} 篇已附开源代码")
    p3 = "；".join(p3_parts) + "。" if p3_parts else ""

    summary = "\n\n".join(p for p in [p1, p2, p3] if p)

    highlights: list[str] = []
    if gh_items:
        r = gh_items[0]
        highlights.append(f"高复用开源：{r.title}（复用 {r.reuse_score:.0f} · Fork {r.raw_metrics.get('forks', 0)}）")
    if lab_items:
        highlights.append(f"闭源/成本信号：{lab_items[0].title}")
    if hotspots.resonant_topics:
        rt = hotspots.resonant_topics[:3]
        highlights.append("跨平台共振：" + " / ".join(f"#{t.tag}({len(t.sources)}源)" for t in rt))
    if upstream_items:
        highlights.append(f"上游前沿：{upstream_items[0].title}")
    elif hn_items:
        highlights.append(f"社区热议：{hn_items[0].title}")

    return RadarBrief(
        generated_at=now_iso,
        mode="heuristic",
        headline=headline,
        summary=summary,
        highlights=highlights[:6],
    )


async def generate_brief(
    items: list[RadarItem],
    hotspots: HotspotsResponse,
    settings: Settings,
) -> RadarBrief:
    heuristic = _build_heuristic_brief(items, hotspots)
    if not settings.llm_api_key or not items:
        return heuristic

    compact_topics = [
        {"tag": t.tag, "count": t.count, "sources": t.sources, "momentum": t.momentum_score}
        for t in hotspots.topics[:10]
    ]
    compact_items = [
        {
            "source": it.source,
            "title": it.title,
            "domain": it.domain,
            "score": it.radar_score,
            "metrics": it.raw_metrics,
        }
        for it in sorted(items, key=lambda x: x.radar_score, reverse=True)[:15]
    ]

    prompt = (
        "你是一位资深的计算机科学与 AI 技术情报分析师。基于以下实时多平台雷达数据，"
        "生成一段简洁专业的中文情报简报。严格返回 JSON 对象，包含字段："
        'headline (字符串, <=28字), summary (字符串, 2-3段中文分析), highlights (字符串数组, 4-5条要点)。\n\n'
        f"热点话题: {json.dumps(compact_topics, ensure_ascii=False)}\n"
        f"高分信号: {json.dumps(compact_items, ensure_ascii=False)}"
    )

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.llm_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            headline = str(parsed.get("headline") or heuristic.headline).strip()
            summary = str(parsed.get("summary") or heuristic.summary).strip()
            highlights = [str(h).strip() for h in (parsed.get("highlights") or []) if str(h).strip()]
            return RadarBrief(
                generated_at=datetime.now(timezone.utc).isoformat(),
                mode="llm",
                headline=headline,
                summary=summary,
                highlights=highlights[:6] or heuristic.highlights,
            )
    except Exception:
        return heuristic
