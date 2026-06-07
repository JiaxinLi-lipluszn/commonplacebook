"""Trust-state helpers.

Numbers are internal routing priors. User-facing output should prefer labels
and evidence trails.
"""

from __future__ import annotations

from typing import Any

from .models import (
    BASE_SOURCE_WEIGHTS,
    SOURCE_EXPERIMENT_RECORD,
    SOURCE_HUMAN_CLAIM,
    SOURCE_LLM_PRIOR,
    SOURCE_WEB_EVIDENCE,
    TRUST_CLAIMED,
    TRUST_CROSS_VALIDATED,
    TRUST_EXPERIMENT_BACKED,
    TRUST_HYPOTHESIS,
    TRUST_REPLICATED,
    TRUST_SOURCED,
    TRUST_SUPPORTED,
)


def base_weight_for_source(source_type: str) -> float:
    return float(BASE_SOURCE_WEIGHTS.get(source_type, 1.0))


def clamp_web_weight(weight: float) -> float:
    return max(1.0, min(2.0, weight))


def adjusted_source_weight(source_type: str, requested_weight: float | None = None) -> float:
    base = base_weight_for_source(source_type)
    if requested_weight is None:
        return base
    if source_type == SOURCE_WEB_EVIDENCE:
        return clamp_web_weight(float(requested_weight))
    return max(0.0, float(requested_weight))


def display_status_for_weight(weight: float, *, has_experiment: bool = False, validations: int = 0) -> str:
    if weight < 1.1:
        return "unverified"
    if weight < 1.4:
        return "plausible"
    if weight < 1.8:
        return "sourced"
    if has_experiment:
        return "experiment_backed"
    if validations and weight >= 1.7:
        return "cross_validated"
    if weight < 2.4:
        return "supported"
    return "well_supported"


def trust_status_for_weight(weight: float, *, source_types: set[str], validations: int) -> str:
    if SOURCE_EXPERIMENT_RECORD in source_types and weight >= 2.0:
        return TRUST_EXPERIMENT_BACKED
    if validations and weight >= 1.7:
        return TRUST_CROSS_VALIDATED
    if SOURCE_WEB_EVIDENCE in source_types and weight >= 1.2:
        return TRUST_SOURCED if weight < 1.8 else TRUST_SUPPORTED
    if SOURCE_HUMAN_CLAIM in source_types or SOURCE_LLM_PRIOR in source_types:
        return TRUST_CLAIMED if weight >= 1.0 else TRUST_HYPOTHESIS
    if weight >= 2.8:
        return TRUST_REPLICATED
    return TRUST_SUPPORTED if weight >= 1.8 else TRUST_HYPOTHESIS


def validation_delta(record: dict[str, Any]) -> float:
    quality = record.get("quality") or {}
    independence = record.get("independence") or {}
    quality_score = float(quality.get("score", 0.0) or 0.0)
    independence_score = float(independence.get("score", 0.0) or 0.0)
    raw_delta = max(0.0, min(0.75, quality_score * independence_score * 0.6))

    participants = record.get("participants") or []
    model_count = sum(1 for p in participants if p.get("kind") == "model")
    if model_count >= 2:
        required = [
            "model_isolation",
            "context_isolation",
            "prompt_isolation",
            "retrieval_corpus_isolation",
            "blind_answer_before_comparison",
        ]
        if not all(bool(independence.get(key)) for key in required):
            return min(raw_delta, 0.1)
    return raw_delta


def aggregate_trust(evidence_items: list[dict[str, Any]], validation_records: list[dict[str, Any]]) -> dict[str, Any]:
    source_types = {item.get("source_type", SOURCE_LLM_PRIOR) for item in evidence_items}
    if not evidence_items:
        source_types = {SOURCE_LLM_PRIOR}
        evidence_weight = 1.0
    else:
        evidence_weight = max(float(item.get("adjusted_weight", item.get("base_weight", 1.0)) or 1.0) for item in evidence_items)

    validation_bonus = min(0.9, sum(validation_delta(record) for record in validation_records))
    aggregate_weight = round(min(3.0, evidence_weight + validation_bonus), 3)
    has_experiment = SOURCE_EXPERIMENT_RECORD in source_types
    validations = len(validation_records)
    return {
        "source_type": ",".join(sorted(source_types)),
        "base_weight": round(evidence_weight, 3),
        "adjusted_weight": round(evidence_weight, 3),
        "aggregate_weight": aggregate_weight,
        "status": trust_status_for_weight(aggregate_weight, source_types=source_types, validations=validations),
        "display_status": display_status_for_weight(aggregate_weight, has_experiment=has_experiment, validations=validations),
        "open_risks": [],
        "decay_policy": "none",
    }
