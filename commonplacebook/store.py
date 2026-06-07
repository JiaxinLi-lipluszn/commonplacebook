"""SQLite fact source for governed collective memory."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import (
    CANON_PROPOSED,
    INGESTION_UNKNOWN,
    UNDERSTANDING_UNKNOWN,
    default_policy,
    default_trust_state,
    default_watch_state,
    now_iso,
)
from .trust import adjusted_source_weight, aggregate_trust, base_weight_for_source
from .watcher import alignment_priority, recommended_action, verification_priority


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(text: str | None, default: Any) -> Any:
    if not text:
        return default
    return json.loads(text)


class MemoryRepo:
    """Small SQLite-backed memory repo.

    The class intentionally keeps records as dictionaries so the schema can
    evolve while the architecture is still being explored.
    """

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def close(self) -> None:
        self.conn.close()

    def init_db(self) -> None:
        self.conn.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS claims (
              claim_id TEXT PRIMARY KEY,
              statement TEXT NOT NULL,
              scope TEXT NOT NULL,
              audience_id TEXT NOT NULL,
              canon_status TEXT NOT NULL,
              trust_state TEXT NOT NULL,
              watch_state TEXT NOT NULL,
              policy_bindings TEXT NOT NULL,
              lineage TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS source_refs (
              source_id TEXT PRIMARY KEY,
              claim_id TEXT NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
              source_type TEXT NOT NULL,
              source_ref TEXT NOT NULL,
              provenance TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evidence_items (
              evidence_id TEXT PRIMARY KEY,
              claim_id TEXT NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
              source_type TEXT NOT NULL,
              base_weight REAL NOT NULL,
              adjusted_weight REAL NOT NULL,
              source_ref TEXT NOT NULL,
              review_state TEXT NOT NULL,
              provenance TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS validation_records (
              validation_id TEXT PRIMARY KEY,
              claim_id TEXT NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
              validation_type TEXT NOT NULL,
              participants TEXT NOT NULL,
              method TEXT NOT NULL,
              independence TEXT NOT NULL,
              quality TEXT NOT NULL,
              validation_scope TEXT NOT NULL,
              weight_delta REAL NOT NULL,
              provenance TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS member_states (
              claim_id TEXT NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
              member_id TEXT NOT NULL,
              ingestion_state TEXT NOT NULL,
              understanding_state TEXT NOT NULL,
              last_verified_method TEXT,
              alignment_access_right INTEGER NOT NULL,
              alignment_required INTEGER NOT NULL,
              alignment_opt_out INTEGER NOT NULL,
              alignment_tracking_enabled INTEGER NOT NULL,
              alignment_tracking_visibility TEXT NOT NULL,
              last_evidence TEXT NOT NULL,
              visibility TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              PRIMARY KEY (claim_id, member_id)
            );

            CREATE TABLE IF NOT EXISTS projections (
              projection_id TEXT PRIMARY KEY,
              owner_id TEXT NOT NULL,
              source_memory_ids TEXT NOT NULL,
              audience_id TEXT NOT NULL,
              visibility TEXT NOT NULL,
              purpose TEXT NOT NULL,
              consent_state TEXT NOT NULL,
              redaction_policy TEXT NOT NULL,
              reversibility_risk TEXT NOT NULL,
              owner_review_required INTEGER NOT NULL,
              owner_reviewed_at TEXT,
              downstream_use_policy TEXT NOT NULL,
              payload TEXT NOT NULL,
              expires_at TEXT,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memory_records (
              memory_id TEXT PRIMARY KEY,
              owner_id TEXT NOT NULL,
              subject_ids TEXT NOT NULL,
              source_scope TEXT NOT NULL,
              sensitivity_class TEXT NOT NULL,
              audience_id TEXT NOT NULL,
              visibility TEXT NOT NULL,
              purpose TEXT NOT NULL,
              consent_state TEXT NOT NULL,
              legal_or_policy_basis TEXT NOT NULL,
              consent_grant_id TEXT,
              allowed_transforms TEXT NOT NULL,
              retention_until TEXT,
              revocation_behavior TEXT NOT NULL,
              derivation_policy TEXT NOT NULL,
              audit_visibility TEXT NOT NULL,
              trust_state TEXT NOT NULL,
              validation_records TEXT NOT NULL,
              watch_state TEXT NOT NULL,
              provenance TEXT NOT NULL,
              payload TEXT NOT NULL,
              created_at TEXT NOT NULL,
              expires_at TEXT
            );

            CREATE TABLE IF NOT EXISTS watcher_events (
              event_id TEXT PRIMARY KEY,
              claim_id TEXT NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
              action_type TEXT NOT NULL,
              verification_priority REAL NOT NULL,
              alignment_priority REAL NOT NULL,
              reason TEXT NOT NULL,
              status TEXT NOT NULL,
              created_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    def add_claim(
        self,
        *,
        claim_id: str,
        statement: str,
        scope: str,
        audience_id: str,
        owner_id: str = "system",
        purpose: str = "public_claim",
        policy_bindings: dict[str, Any] | None = None,
        trust_state: dict[str, Any] | None = None,
        watch_state: dict[str, Any] | None = None,
        canon_status: str = CANON_PROPOSED,
        lineage: dict[str, Any] | None = None,
    ) -> str:
        now = now_iso()
        policy = policy_bindings or default_policy(owner_id=owner_id, audience_id=audience_id, purpose=purpose, visibility="group")
        trust = trust_state or default_trust_state()
        watch = watch_state or default_watch_state()
        self.conn.execute(
            """
            INSERT INTO claims (
              claim_id, statement, scope, audience_id, canon_status,
              trust_state, watch_state, policy_bindings, lineage, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (claim_id, statement, scope, audience_id, canon_status, _json(trust), _json(watch), _json(policy), _json(lineage or {}), now, now),
        )
        self.conn.commit()
        return claim_id

    def add_evidence(
        self,
        *,
        evidence_id: str,
        claim_id: str,
        source_type: str,
        source_ref: str,
        adjusted_weight: float | None = None,
        review_state: str = "unchecked",
        provenance: dict[str, Any] | None = None,
    ) -> str:
        base = base_weight_for_source(source_type)
        adjusted = adjusted_source_weight(source_type, adjusted_weight)
        now = now_iso()
        self.conn.execute(
            """
            INSERT INTO evidence_items (
              evidence_id, claim_id, source_type, base_weight, adjusted_weight,
              source_ref, review_state, provenance, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (evidence_id, claim_id, source_type, base, adjusted, source_ref, review_state, _json(provenance or {}), now),
        )
        self._refresh_claim_trust(claim_id)
        self.conn.commit()
        return evidence_id

    def add_validation(
        self,
        *,
        validation_id: str,
        claim_id: str,
        participants: list[dict[str, Any]],
        method: str,
        independence: dict[str, Any],
        quality: dict[str, Any],
        validation_scope: str,
        validation_type: str = "cross_validation",
        provenance: dict[str, Any] | None = None,
    ) -> str:
        from .trust import validation_delta

        record = {
            "participants": participants,
            "independence": independence,
            "quality": quality,
        }
        delta = validation_delta(record)
        now = now_iso()
        self.conn.execute(
            """
            INSERT INTO validation_records (
              validation_id, claim_id, validation_type, participants, method,
              independence, quality, validation_scope, weight_delta, provenance, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                validation_id,
                claim_id,
                validation_type,
                _json(participants),
                method,
                _json(independence),
                _json(quality),
                validation_scope,
                delta,
                _json(provenance or {}),
                now,
            ),
        )
        self._refresh_claim_trust(claim_id)
        self.conn.commit()
        return validation_id

    def set_member_state(
        self,
        *,
        claim_id: str,
        member_id: str,
        ingestion_state: str = INGESTION_UNKNOWN,
        understanding_state: str = UNDERSTANDING_UNKNOWN,
        last_verified_method: str | None = None,
        alignment_access_right: bool = True,
        alignment_required: bool = True,
        alignment_opt_out: bool = False,
        alignment_tracking_enabled: bool = True,
        alignment_tracking_visibility: str = "group_aggregate",
        last_evidence: dict[str, Any] | None = None,
        visibility: str = "group_projection",
    ) -> None:
        now = now_iso()
        self.conn.execute(
            """
            INSERT INTO member_states (
              claim_id, member_id, ingestion_state, understanding_state,
              last_verified_method, alignment_access_right, alignment_required,
              alignment_opt_out, alignment_tracking_enabled, alignment_tracking_visibility,
              last_evidence, visibility, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(claim_id, member_id) DO UPDATE SET
              ingestion_state=excluded.ingestion_state,
              understanding_state=excluded.understanding_state,
              last_verified_method=excluded.last_verified_method,
              alignment_access_right=excluded.alignment_access_right,
              alignment_required=excluded.alignment_required,
              alignment_opt_out=excluded.alignment_opt_out,
              alignment_tracking_enabled=excluded.alignment_tracking_enabled,
              alignment_tracking_visibility=excluded.alignment_tracking_visibility,
              last_evidence=excluded.last_evidence,
              visibility=excluded.visibility,
              updated_at=excluded.updated_at
            """,
            (
                claim_id,
                member_id,
                ingestion_state,
                understanding_state,
                last_verified_method,
                int(alignment_access_right),
                int(alignment_required),
                int(alignment_opt_out),
                int(alignment_tracking_enabled),
                alignment_tracking_visibility,
                _json(last_evidence or {}),
                visibility,
                now,
            ),
        )
        self.conn.commit()

    def add_projection(
        self,
        *,
        projection_id: str,
        owner_id: str,
        source_memory_ids: list[str],
        audience_id: str,
        purpose: str,
        payload: dict[str, Any],
        visibility: str = "shareable_projection",
        consent_state: str = "explicit_approved",
        redaction_policy: str = "minimal",
        reversibility_risk: str = "low",
        owner_review_required: bool = True,
        owner_reviewed_at: str | None = None,
        downstream_use_policy: dict[str, Any] | None = None,
        expires_at: str | None = None,
    ) -> str:
        now = now_iso()
        downstream = downstream_use_policy or {
            "can_quote": False,
            "can_reshare": False,
            "can_train_or_index": False,
            "expires_at": expires_at,
        }
        self.conn.execute(
            """
            INSERT INTO projections (
              projection_id, owner_id, source_memory_ids, audience_id, visibility,
              purpose, consent_state, redaction_policy, reversibility_risk,
              owner_review_required, owner_reviewed_at, downstream_use_policy,
              payload, expires_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                projection_id,
                owner_id,
                _json(source_memory_ids),
                audience_id,
                visibility,
                purpose,
                consent_state,
                redaction_policy,
                reversibility_risk,
                int(owner_review_required),
                owner_reviewed_at,
                _json(downstream),
                _json(payload),
                expires_at,
                now,
            ),
        )
        self.conn.commit()
        return projection_id

    def get_claim(self, claim_id: str) -> dict[str, Any]:
        row = self.conn.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()
        if row is None:
            raise KeyError(f"unknown claim: {claim_id}")
        return self._claim_from_row(row)

    def list_claims(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM claims ORDER BY created_at").fetchall()
        return [self._claim_from_row(row) for row in rows]

    def watcher_candidates(self) -> list[dict[str, Any]]:
        claims = self.list_claims()
        for claim in claims:
            claim["recommended_action"] = recommended_action(claim)
            claim["verification_priority"] = verification_priority(claim)
            claim["alignment_priority"] = alignment_priority(claim)
        return sorted(
            claims,
            key=lambda item: (item["recommended_action"] != "notice", item["verification_priority"], item["alignment_priority"]),
            reverse=True,
        )

    def record_watcher_event(self, *, event_id: str, claim_id: str, reason: str, status: str = "open") -> str:
        claim = self.get_claim(claim_id)
        action = recommended_action(claim)
        now = now_iso()
        self.conn.execute(
            """
            INSERT INTO watcher_events (
              event_id, claim_id, action_type, verification_priority,
              alignment_priority, reason, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                claim_id,
                action,
                verification_priority(claim),
                alignment_priority(claim),
                reason,
                status,
                now,
            ),
        )
        self.conn.commit()
        return event_id

    def _refresh_claim_trust(self, claim_id: str) -> None:
        evidence = [dict(row) for row in self.conn.execute("SELECT * FROM evidence_items WHERE claim_id = ?", (claim_id,)).fetchall()]
        validations = []
        for row in self.conn.execute("SELECT * FROM validation_records WHERE claim_id = ?", (claim_id,)).fetchall():
            validations.append(
                {
                    "participants": _loads(row["participants"], []),
                    "independence": _loads(row["independence"], {}),
                    "quality": _loads(row["quality"], {}),
                }
            )
        trust = aggregate_trust(evidence, validations)
        self.conn.execute(
            "UPDATE claims SET trust_state = ?, updated_at = ? WHERE claim_id = ?",
            (_json(trust), now_iso(), claim_id),
        )

    def _claim_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "claim_id": row["claim_id"],
            "statement": row["statement"],
            "scope": row["scope"],
            "audience_id": row["audience_id"],
            "canon_status": row["canon_status"],
            "trust_state": _loads(row["trust_state"], {}),
            "watch_state": _loads(row["watch_state"], {}),
            "policy_bindings": _loads(row["policy_bindings"], {}),
            "lineage": _loads(row["lineage"], {}),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
