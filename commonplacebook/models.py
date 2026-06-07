"""Shared constants and default record builders."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


SOURCE_LLM_PRIOR = "llm_prior"
SOURCE_HUMAN_CLAIM = "human_claim"
SOURCE_WEB_EVIDENCE = "web_evidence"
SOURCE_EXPERIMENT_RECORD = "experiment_record"

BASE_SOURCE_WEIGHTS = {
    SOURCE_LLM_PRIOR: 1.0,
    SOURCE_HUMAN_CLAIM: 1.0,
    SOURCE_WEB_EVIDENCE: 1.4,
    SOURCE_EXPERIMENT_RECORD: 2.0,
}

TRUST_HYPOTHESIS = "hypothesis"
TRUST_CLAIMED = "claimed"
TRUST_SOURCED = "sourced"
TRUST_SUPPORTED = "supported"
TRUST_CROSS_VALIDATED = "cross_validated"
TRUST_EXPERIMENT_BACKED = "experiment_backed"
TRUST_REPLICATED = "replicated"
TRUST_CONTESTED = "contested"
TRUST_RETRACTED = "retracted"

CANON_PROPOSED = "proposed"
CANON_CONTESTED = "contested"
CANON_ACCEPTED = "accepted"
CANON_RETRACTED = "retracted"

INGESTION_UNKNOWN = "unknown"
INGESTION_NOT_ASSIGNED = "not_assigned"
INGESTION_ASSIGNED = "assigned"
INGESTION_DELIVERED_TO_COPILOT = "delivered_to_copilot"
INGESTION_OPENED = "opened"
INGESTION_STUDIED = "studied"
INGESTION_ARCHIVED = "archived"

UNDERSTANDING_UNKNOWN = "unknown"
UNDERSTANDING_CLAIMED = "claimed_understood"
UNDERSTANDING_QUIZ_VERIFIED = "quiz_verified"
UNDERSTANDING_TEACHBACK_VERIFIED = "teachback_verified"
UNDERSTANDING_APPLICATION_VERIFIED = "application_verified"
UNDERSTANDING_UNCERTAIN = "uncertain"
UNDERSTANDING_BLOCKED = "blocked"
UNDERSTANDING_STALE = "stale"

ACTION_NOTICE = "notice"
ACTION_SUGGEST_REVIEW = "suggest_review"
ACTION_REQUEST_EXPERT_VALIDATION = "request_expert_validation"
ACTION_OPEN_DEBATE = "open_debate"
ACTION_SCHEDULE_LEARNING_SYNC = "schedule_learning_sync"
ACTION_FREEZE_OR_DEPRECATE = "freeze_or_deprecate_claim"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def default_trust_state(source_type: str = SOURCE_LLM_PRIOR) -> dict[str, Any]:
    base = BASE_SOURCE_WEIGHTS.get(source_type, 1.0)
    return {
        "source_type": source_type,
        "base_weight": base,
        "adjusted_weight": base,
        "aggregate_weight": base,
        "status": TRUST_CLAIMED if source_type in {SOURCE_LLM_PRIOR, SOURCE_HUMAN_CLAIM} else TRUST_SOURCED,
        "display_status": "unverified" if source_type in {SOURCE_LLM_PRIOR, SOURCE_HUMAN_CLAIM} else "sourced",
        "last_reviewed_at": None,
        "open_risks": [],
        "decay_policy": "none",
    }


def default_watch_state() -> dict[str, Any]:
    return {
        "importance": "medium",
        "uncertainty": "medium",
        "alignment_policy": "all_authorized_members_by_default",
        "alignment_gap": "none",
        "human_opt_out_members": [],
        "next_check_at": None,
        "next_sync_at": None,
        "assigned_experts": [],
        "claim_impact": 1.0,
        "staleness": 1.0,
        "contradiction_signal": 1.0,
        "downstream_dependency_count": 1.0,
        "member_relevance": 1.0,
        "concept_centrality": 1.0,
        "misunderstanding_risk": 1.0,
        "upcoming_use": 1.0,
        "group_dependency": 1.0,
    }


def default_policy(
    *,
    owner_id: str,
    audience_id: str,
    purpose: str,
    visibility: str = "group",
    subject_ids: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "owner_id": owner_id,
        "subject_ids": subject_ids or [owner_id],
        "source_scope": "public_thread",
        "sensitivity_class": "normal",
        "audience_id": audience_id,
        "visibility": visibility,
        "purpose": purpose,
        "consent_state": "implicit_protocol",
        "legal_or_policy_basis": "group_norm",
        "consent_grant_id": None,
        "allowed_transforms": {
            "summarize": True,
            "anonymize": True,
            "quote": False,
            "quiz": True,
            "index": False,
            "reshare": False,
        },
        "retention_until": None,
        "revocation_behavior": "withdraw_projection",
        "derivation_policy": "derived_records_inherit_restrictions",
        "audit_visibility": "owner",
    }
