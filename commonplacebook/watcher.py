"""Knowledge watcher scoring and routing."""

from __future__ import annotations

from typing import Any

from .models import (
    ACTION_FREEZE_OR_DEPRECATE,
    ACTION_NOTICE,
    ACTION_OPEN_DEBATE,
    ACTION_REQUEST_EXPERT_VALIDATION,
    ACTION_SCHEDULE_LEARNING_SYNC,
    ACTION_SUGGEST_REVIEW,
    TRUST_CONTESTED,
    TRUST_RETRACTED,
)


LEVELS = {"none": 0.0, "low": 0.5, "medium": 1.0, "high": 1.5}


def _level(value: Any, default: float = 1.0) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    return LEVELS.get(str(value), default)


def verification_priority(claim: dict[str, Any]) -> float:
    watch = claim.get("watch_state") or {}
    return round(
        _level(watch.get("claim_impact"), 1.0)
        * _level(watch.get("uncertainty"), 1.0)
        * _level(watch.get("staleness"), 1.0)
        * _level(watch.get("contradiction_signal"), 1.0)
        * _level(watch.get("downstream_dependency_count"), 1.0),
        3,
    )


def alignment_priority(claim: dict[str, Any]) -> float:
    watch = claim.get("watch_state") or {}
    return round(
        _level(watch.get("member_relevance"), 1.0)
        * _level(watch.get("concept_centrality"), 1.0)
        * _level(watch.get("misunderstanding_risk"), 1.0)
        * _level(watch.get("upcoming_use"), 1.0)
        * _level(watch.get("group_dependency"), 1.0),
        3,
    )


def recommended_action(claim: dict[str, Any]) -> str:
    trust = claim.get("trust_state") or {}
    watch = claim.get("watch_state") or {}
    status = trust.get("status")
    aggregate = float(trust.get("aggregate_weight", trust.get("adjusted_weight", 1.0)) or 1.0)
    importance = watch.get("importance", "medium")
    uncertainty = watch.get("uncertainty", "medium")
    alignment_gap = watch.get("alignment_gap", "none")

    if status == TRUST_RETRACTED:
        return ACTION_FREEZE_OR_DEPRECATE
    if status == TRUST_CONTESTED and importance == "high":
        return ACTION_OPEN_DEBATE
    if aggregate >= 1.8 and alignment_gap in {"medium", "high"}:
        return ACTION_SCHEDULE_LEARNING_SYNC
    if aggregate < 1.4 and importance == "high":
        return ACTION_REQUEST_EXPERT_VALIDATION
    if uncertainty == "high" or watch.get("staleness") == "high":
        return ACTION_SUGGEST_REVIEW
    return ACTION_NOTICE
