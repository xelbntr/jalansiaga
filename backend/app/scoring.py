"""Weighted maintenance priority scoring algorithm and domain metadata."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from app.models import PriorityConfig, Report, utcnow

SeverityLevel = Literal["rendah", "sedang", "berat"]
TrafficLevel = Literal["rendah", "sedang", "tinggi"]
PriorityTier = Literal["kritis", "tinggi", "sedang", "rendah"]

DAMAGE_CLASS_META: dict[str, dict[str, Any]] = {
    "D40": {
        "label_en": "Pothole",
        "label_id": "Lubang Jalan",
        "base_weight": 0.68,
    },
    "D20": {
        "label_en": "Alligator Crack",
        "label_id": "Retak Kulit Buaya",
        "base_weight": 0.54,
    },
    "D10": {
        "label_en": "Transverse Crack",
        "label_id": "Retak Melintang",
        "base_weight": 0.38,
    },
    "D00": {
        "label_en": "Longitudinal Crack",
        "label_id": "Retak Memanjang",
        "base_weight": 0.30,
    },
}

SEVERITY_SCORES: dict[str, float] = {
    "rendah": 0.35,
    "sedang": 0.68,
    "berat": 1.00,
}

TRAFFIC_SCORES: dict[str, float] = {
    "rendah": 0.30,
    "sedang": 0.65,
    "tinggi": 1.00,
}

ACTIVE_STATUSES: frozenset[str] = frozenset(
    {"pending_verification", "verified", "scheduled", "in_progress"}
)

ALL_STATUSES: frozenset[str] = ACTIVE_STATUSES | frozenset({"resolved", "rejected"})


@dataclass(frozen=True)
class PriorityBreakdown:
    """Transparent breakdown of a report's 0-100 maintenance priority score."""

    score: float
    tier: PriorityTier
    severity_factor: float
    traffic_factor: float
    age_factor: float
    days_elapsed: int
    ai_severity: SeverityLevel
    effective_severity: SeverityLevel


def compute_auto_severity(detections: Sequence[Any]) -> tuple[float, SeverityLevel]:
    """Compute severity factor [0, 1] and label from active damage detections."""
    active = [
        d
        for d in detections
        if getattr(d, "status", "active") == "active" and d.damage_class in DAMAGE_CLASS_META
    ]
    if not active:
        return 0.20, "rendah"

    max_base = max(float(DAMAGE_CLASS_META[d.damage_class]["base_weight"]) for d in active)
    top_conf = max(
        float(getattr(d, "confidence", 1.0))
        for d in active
        if float(DAMAGE_CLASS_META[d.damage_class]["base_weight"]) == max_base
    )
    conf_bonus = 0.12 * max(0.0, min(1.0, top_conf))
    total_area = sum(
        max(0.0, float(d.x2) - float(d.x1)) * max(0.0, float(d.y2) - float(d.y1))
        for d in active
    )
    area_bonus = min(0.14, total_area * 0.45)
    count_bonus = min(0.12, 0.04 * max(0, len(active) - 1))
    factor = min(1.0, round(max_base + conf_bonus + area_bonus + count_bonus, 4))

    if factor >= 0.78:
        tier: SeverityLevel = "berat"
    elif factor >= 0.48:
        tier = "sedang"
    else:
        tier = "rendah"

    return factor, tier


def priority_tier_for_score(score: float) -> PriorityTier:
    """Map a 0-100 priority score into an Indonesian priority tier."""
    if score >= 75.0:
        return "kritis"
    if score >= 55.0:
        return "tinggi"
    if score >= 35.0:
        return "sedang"
    return "rendah"


def compute_priority(
    detections: Sequence[Any],
    verified_severity: str | None,
    traffic_level: str,
    created_at: datetime,
    config: PriorityConfig,
    now: datetime | None = None,
) -> PriorityBreakdown:
    """Compute the weighted 0-100 maintenance priority score and factor breakdown."""
    reference_now = now or utcnow()
    created_naive = created_at.replace(tzinfo=None) if created_at.tzinfo else created_at
    ref_naive = reference_now.replace(tzinfo=None) if reference_now.tzinfo else reference_now

    auto_factor, ai_severity = compute_auto_severity(detections)

    if verified_severity and verified_severity in SEVERITY_SCORES:
        severity_factor = SEVERITY_SCORES[verified_severity]
        effective_severity: SeverityLevel = verified_severity  # type: ignore[assignment]
    else:
        severity_factor = auto_factor
        effective_severity = ai_severity

    traffic_factor = TRAFFIC_SCORES.get(traffic_level, TRAFFIC_SCORES["sedang"])

    days_elapsed = max(0, (ref_naive - created_naive).days)
    age_cap = max(1, int(config.age_cap_days))
    age_factor = min(1.0, round(days_elapsed / age_cap, 4))

    raw_score = 100.0 * (
        float(config.weight_severity) * severity_factor
        + float(config.weight_traffic) * traffic_factor
        + float(config.weight_age) * age_factor
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)
    tier = priority_tier_for_score(score)

    return PriorityBreakdown(
        score=score,
        tier=tier,
        severity_factor=round(severity_factor, 4),
        traffic_factor=round(traffic_factor, 4),
        age_factor=age_factor,
        days_elapsed=days_elapsed,
        ai_severity=ai_severity,
        effective_severity=effective_severity,
    )


def apply_priority_to_report(
    report: Report,
    detections: Sequence[Any],
    config: PriorityConfig,
    now: datetime | None = None,
    force: bool = False,
) -> PriorityBreakdown:
    """Update report's AI severity and (when active or forced) priority score & tier."""
    breakdown = compute_priority(
        detections=detections,
        verified_severity=report.verified_severity,
        traffic_level=report.traffic_level,
        created_at=report.created_at,
        config=config,
        now=now,
    )
    report.ai_severity = breakdown.ai_severity
    if force or report.status in ACTIVE_STATUSES:
        report.priority_score = breakdown.score
        report.priority_tier = breakdown.tier
    return breakdown
