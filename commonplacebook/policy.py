"""Policy checks for memory and projection records."""

from __future__ import annotations

from typing import Any


def can_transform(policy: dict[str, Any], transform: str) -> bool:
    transforms = policy.get("allowed_transforms") or {}
    return bool(transforms.get(transform, False))


def can_use_record(
    policy: dict[str, Any],
    *,
    actor_id: str,
    audience_id: str,
    purpose: str,
    transform: str = "summarize",
) -> bool:
    if policy.get("consent_state") == "revoked":
        return False
    if not can_transform(policy, transform):
        return False
    if actor_id == policy.get("owner_id"):
        return True
    if audience_id != policy.get("audience_id"):
        return False
    if purpose != policy.get("purpose") and policy.get("purpose") != "public_claim":
        return False
    return policy.get("visibility") in {"shareable_projection", "group", "canon", "public"}


def projection_safe_for_audience(projection: dict[str, Any]) -> bool:
    if projection.get("consent_state") == "revoked":
        return False
    if projection.get("owner_review_required") and not projection.get("owner_reviewed_at"):
        return False
    if projection.get("reversibility_risk") == "high":
        return False
    downstream = projection.get("downstream_use_policy") or {}
    return not downstream.get("can_reshare", False)


def alignment_target_for_members(
    member_ids: list[str],
    *,
    human_opt_out_members: list[str] | None = None,
    human_policy_excluded_members: list[str] | None = None,
) -> list[str]:
    opt_out = set(human_opt_out_members or [])
    excluded = set(human_policy_excluded_members or [])
    return [member_id for member_id in member_ids if member_id not in opt_out and member_id not in excluded]
