from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone

from backend.analyzer.taxonomy import DOMAINS
from backend.models import DomainStat, HotspotTopic, HotspotsResponse, RadarItem


def _parse_iso(ts: str, fallback: datetime) -> datetime:
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return fallback


def _clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, val)), 1)


def score_item(item: RadarItem, now: datetime | None = None) -> RadarItem:
    ref = now or datetime.now(timezone.utc)
    published_dt = _parse_iso(item.published_at, ref)
    age_hours = max(1.0, (ref - published_dt).total_seconds() / 3600.0)
    age_days = age_hours / 24.0
    m = item.raw_metrics or {}
    ex = item.extra or {}

    reuse = 30.0
    anomaly = 30.0
    anomaly_reason = ""

    if item.source == "github":
        item.signal_stage = "opensource"
        stars = max(0, int(m.get("stars") or 0))
        forks = max(0, int(m.get("forks") or 0))
        open_issues = max(0, int(m.get("open_issues") or 0))
        stars_per_day = max(0.0, float(m.get("stars_per_day") or 0.0))
        forks_per_day = max(0.0, float(m.get("forks_per_day") or (forks / max(1.0, age_days))))
        fork_ratio = float(m.get("fork_ratio") if m.get("fork_ratio") is not None else (forks / max(stars, 1)))
        is_infra = bool(ex.get("is_infra_tool"))
        is_demo = bool(ex.get("is_demo_like"))
        repo_age = float(m.get("age_days") or age_days)

        # Ecosystem Reuse Score: prioritizes Fork velocity, healthy Fork/Star ratio, active Issues/PRs, and infra nature.
        fork_vel_norm = min(1.0, math.log10(forks_per_day + 1) / 2.2)
        ratio_bonus = min(28.0, (min(fork_ratio, 0.35) / 0.35) * 28.0)
        issue_engagement = min(14.0, math.log10(open_issues + 1) * 4.5)
        infra_bonus = 16.0 if is_infra else 0.0
        demo_penalty = 22.0 if is_demo else 0.0
        reuse = fork_vel_norm * 42.0 + ratio_bonus + issue_engagement + infra_bonus - demo_penalty

        star_component = min(1.0, math.log10(stars + 1) / 4.8) * 34.0
        velocity_raw = min(1.0, math.log10(stars_per_day + 1) / 2.7)
        recency = math.exp(-age_days / 12.0) * 14.0
        # Blend star scale with reuse & velocity so one-off star demos don't dominate!
        radar = star_component + _clamp(reuse) * 0.34 + velocity_raw * 20.0 + recency - (10.0 if is_demo else 0.0)
        velocity = velocity_raw * 52.0 + fork_vel_norm * 32.0 + math.exp(-age_days / 7.0) * 16.0

        # Anomaly: young infra tool with rapid fork adoption or unusually high fork/star ratio
        young_boost = 20.0 if repo_age <= 21.0 else (10.0 if repo_age <= 60.0 else 0.0)
        anomaly = _clamp(reuse * 0.52 + fork_vel_norm * 26.0 + young_boost + (8.0 if is_infra else 0.0) - (20.0 if is_demo else 0.0))
        if is_demo:
            anomaly_reason = f"演示/合集类仓库预警 · Fork/Star {fork_ratio*100:.1f}%"
        elif fork_ratio >= 0.14 or forks_per_day >= 10:
            kind_label = "底层基础设施" if is_infra else "高复用开源项目"
            anomaly_reason = f"{kind_label} · Fork/Star {fork_ratio*100:.1f}%，日均 +{forks_per_day:.1f} Forks"
        elif is_infra:
            anomaly_reason = f"生态复用工具 · {forks} Forks / {open_issues} 活跃 Issues"

    elif item.source == "labs":
        item.signal_stage = "closed_lab"
        kind = ex.get("kind")
        recency_factor = math.exp(-age_days / 21.0)
        if kind == "model_pricing":
            in_p = float(m.get("input_price_per_m") or 0.0)
            out_p = float(m.get("output_price_per_m") or 0.0)
            ctx = int(m.get("context_length") or 0)
            is_low_cost = bool(m.get("is_low_cost"))
            ctx_bonus = 14.0 if ctx >= 200_000 else (8.0 if ctx >= 100_000 else 0.0)
            cost_bonus = 18.0 if is_low_cost else 6.0
            radar = 48.0 + recency_factor * 24.0 + cost_bonus + ctx_bonus
            velocity = 44.0 + recency_factor * 38.0 + (14.0 if is_low_cost else 4.0)
            reuse = 58.0 + (20.0 if is_low_cost else 8.0) + ctx_bonus * 0.8
            anomaly = 52.0 + recency_factor * 24.0 + (18.0 if is_low_cost else 6.0) + (8.0 if ctx >= 200_000 else 0.0)
            if is_low_cost:
                anomaly_reason = f"闭源/前沿成本信号 · API 仅 ${in_p:g}/${out_p:g} / 1M Tokens"
            else:
                anomaly_reason = f"闭源大厂新模型 · ${in_p:g}/${out_p:g} / 1M" + (f" · {ctx//1000}K 上下文" if ctx >= 1000 else "")
        else:
            radar = 62.0 + recency_factor * 28.0
            velocity = 54.0 + recency_factor * 36.0
            reuse = 60.0 + recency_factor * 20.0
            anomaly = 62.0 + recency_factor * 26.0
            lab = ex.get("lab") or item.author or "闭源实验室"
            anomaly_reason = f"{lab} 官方发布动向 · 影响上下游生态与产品形态"

    elif item.source == "hackernews":
        url_l = item.url.lower()
        item.signal_stage = "upstream" if ("arxiv.org" in url_l or "arena" in item.title.lower() or "benchmark" in item.title.lower()) else "opensource"
        points = max(0, int(m.get("points") or 0))
        comments = max(0, int(m.get("comments") or 0))
        pts_per_hr = points / max(1.0, age_hours)
        debate_ratio = comments / max(points, 1)
        pts_component = min(1.0, math.log10(points + 1) / 3.0) * 48.0
        cmt_component = min(1.0, math.log10(comments + 1) / 2.6) * 28.0
        vel_raw = min(1.0, math.log10(pts_per_hr + 1) / 2.1)
        recency = math.exp(-age_hours / 36.0) * 14.0
        radar = pts_component + cmt_component + vel_raw * 14.0 + recency
        velocity = vel_raw * 80.0 + math.exp(-age_hours / 18.0) * 20.0
        reuse = 36.0 + (22.0 if "github.com" in url_l else 0.0) + min(26.0, math.log10(comments + 1) * 11.0)
        anomaly = _clamp(vel_raw * 46.0 + min(34.0, debate_ratio * 28.0) + math.exp(-age_hours / 24.0) * 20.0)
        if debate_ratio >= 0.75 and comments >= 60:
            anomaly_reason = f"社区高争议/高密度讨论 · {comments} 评论 / {points} pts"
        elif "github.com" in url_l:
            anomaly_reason = f"HN 热议开源项目 · {points} pts，高速度扩散"

    elif item.source == "arxiv":
        item.signal_stage = "upstream"
        cat_count = max(1, int(m.get("category_count") or 1))
        has_code = int(m.get("has_code") or 0)
        is_benchmark = int(m.get("is_benchmark") or 0)
        is_new_method = int(m.get("is_new_method") or 0)
        recency_factor = math.exp(-age_hours / 96.0)
        cat_bonus = min(14.0, (cat_count - 1) * 4.5)
        code_bonus = 18.0 if has_code else 0.0
        bench_bonus = 12.0 if is_benchmark else 0.0
        method_bonus = 8.0 if is_new_method else 0.0
        radar = 36.0 + recency_factor * 24.0 + cat_bonus + code_bonus + bench_bonus + method_bonus * 0.5
        velocity = recency_factor * 62.0 + (18.0 if has_code else 0.0) + (12.0 if is_benchmark else 0.0) + min(8.0, cat_count * 2.5)
        reuse = 32.0 + (34.0 if has_code else 0.0) + (24.0 if is_benchmark else 0.0) + (10.0 if is_new_method else 0.0)
        anomaly = 40.0 + (22.0 if has_code else 0.0) + (18.0 if is_benchmark else 0.0) + (12.0 if is_new_method else 0.0) + cat_bonus * 0.6
        if is_benchmark and has_code:
            anomaly_reason = "上游新评测/基准 + 公开代码 · 易成为后续论文与模型标尺"
        elif is_benchmark:
            anomaly_reason = "上游新评测基准 · 提前捕捉下一阶段能力评估方向"
        elif has_code:
            anomaly_reason = "前沿论文已同步开源代码 · 领先开源爆火 1–3 个月"

    elif item.source == "huggingface":
        item.signal_stage = "upstream"
        upvotes = max(0, int(m.get("upvotes") or 0))
        comments = max(0, int(m.get("comments") or 0))
        has_code = int(m.get("has_code") or 0)
        is_benchmark = int(m.get("is_benchmark") or 0)
        up_component = min(1.0, math.log10(upvotes + 1) / 2.4) * 52.0
        cmt_component = min(1.0, math.log10(comments + 1) / 1.8) * 14.0
        recency_factor = math.exp(-age_hours / 72.0)
        radar = 16.0 + up_component + cmt_component + recency_factor * 18.0 + (8.0 if has_code else 0.0)
        velocity = min(1.0, math.log10(upvotes + 1) / 2.1) * 65.0 + recency_factor * 35.0
        reuse = 38.0 + (28.0 if has_code else 0.0) + (18.0 if is_benchmark else 0.0) + min(16.0, math.log10(upvotes + 1) * 8.0)
        anomaly = 42.0 + min(30.0, math.log10(upvotes + 1) * 14.0) + (16.0 if has_code else 0.0) + (12.0 if is_benchmark else 0.0)
        if upvotes >= 20 or has_code:
            anomaly_reason = f"HF 社区高票上游论文 · {upvotes} upvotes" + (" · 附开源仓库" if has_code else "")

    else:
        radar = 40.0
        velocity = 30.0

    item.radar_score = _clamp(radar)
    item.velocity_score = _clamp(velocity)
    item.reuse_score = _clamp(reuse)
    item.anomaly_score = _clamp(anomaly)
    item.anomaly_reason = anomaly_reason
    return item


def select_weekly_anomalies(items: list[RadarItem], limit: int = 4) -> list[RadarItem]:
    """Select the top anomalous signals diversified across opensource, closed_lab, and upstream."""
    if not items:
        return []
    ranked = sorted(items, key=lambda x: (x.anomaly_score, x.reuse_score, x.velocity_score), reverse=True)
    picked: list[RadarItem] = []
    seen_ids: set[str] = set()

    # First ensure at least 1 top anomaly from each strategic layer when available
    for stage in ("opensource", "closed_lab", "upstream"):
        for it in ranked:
            if it.signal_stage == stage and it.id not in seen_ids:
                picked.append(it)
                seen_ids.add(it.id)
                break
        if len(picked) >= limit:
            break

    # Fill remaining slots with highest overall anomaly_score
    for it in ranked:
        if len(picked) >= limit:
            break
        if it.id not in seen_ids:
            picked.append(it)
            seen_ids.add(it.id)

    return picked[:limit]


def analyze_hotspots(items: list[RadarItem]) -> HotspotsResponse:
    now_iso = datetime.now(timezone.utc).isoformat()
    if not items:
        return HotspotsResponse(
            generated_at=now_iso,
            total_items=0,
            domains=[
                DomainStat(domain=d, count=0, avg_score=0.0, max_score=0.0)
                for d in DOMAINS
            ],
            topics=[],
            resonant_topics=[],
            fastest_rising=[],
        )

    domain_groups: dict[str, list[RadarItem]] = defaultdict(list)
    tag_groups: dict[str, list[RadarItem]] = defaultdict(list)

    for item in items:
        domain_groups[item.domain].append(item)
        for tag in set(item.tags):
            cleaned = tag.strip()
            if cleaned and len(cleaned) >= 2:
                tag_groups[cleaned].append(item)

    domain_stats: list[DomainStat] = []
    for domain in DOMAINS:
        group = domain_groups.get(domain, [])
        if not group:
            domain_stats.append(DomainStat(domain=domain, count=0, avg_score=0.0, max_score=0.0))
            continue
        top_item = max(group, key=lambda x: x.radar_score)
        tag_counts: dict[str, int] = defaultdict(int)
        for it in group:
            for t in it.tags:
                tag_counts[t] += 1
        top_tags = [k for k, _ in sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]
        domain_stats.append(
            DomainStat(
                domain=domain,
                count=len(group),
                avg_score=round(sum(x.radar_score for x in group) / len(group), 1),
                max_score=round(top_item.radar_score, 1),
                top_item_title=top_item.title,
                top_item_url=top_item.url,
                top_tags=top_tags,
            )
        )
    domain_stats.sort(key=lambda d: (d.count * 0.55 + d.avg_score * 0.45), reverse=True)

    topics: list[HotspotTopic] = []
    for tag, group in tag_groups.items():
        if len(group) < 2 and tag.lower().startswith("cs."):
            continue
        sources = sorted({x.source for x in group})
        avg_score = round(sum(x.radar_score for x in group) / len(group), 1)
        cross_platform = len(sources) >= 2
        cross_bonus = (len(sources) - 1) * 14.0
        momentum = _clamp(avg_score * 0.55 + min(32.0, math.log2(len(group) + 1) * 11.0) + cross_bonus)
        topics.append(
            HotspotTopic(
                tag=tag,
                count=len(group),
                avg_score=avg_score,
                momentum_score=momentum,
                sources=sources,
                cross_platform=cross_platform,
            )
        )

    topics.sort(key=lambda t: (t.cross_platform, t.momentum_score, t.count), reverse=True)
    top_topics = topics[:20]
    resonant_topics = [t for t in topics if t.cross_platform][:10]
    fastest_rising = sorted(items, key=lambda x: (x.velocity_score, x.reuse_score, x.radar_score), reverse=True)[:5]

    return HotspotsResponse(
        generated_at=now_iso,
        total_items=len(items),
        domains=domain_stats,
        topics=top_topics,
        resonant_topics=resonant_topics,
        fastest_rising=fastest_rising,
    )
