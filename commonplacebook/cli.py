"""Command-line interface for the CoEducation memory repo."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .store import MemoryRepo


def _repo(path: str) -> MemoryRepo:
    repo = MemoryRepo(Path(path))
    repo.init_db()
    return repo


def cmd_init(args: argparse.Namespace) -> None:
    repo = _repo(args.db)
    repo.close()
    print(f"initialized {args.db}")


def cmd_add_claim(args: argparse.Namespace) -> None:
    repo = _repo(args.db)
    repo.add_claim(
        claim_id=args.claim_id,
        statement=args.statement,
        scope=args.scope,
        audience_id=args.audience,
        owner_id=args.owner,
    )
    repo.close()
    print(args.claim_id)


def cmd_add_evidence(args: argparse.Namespace) -> None:
    repo = _repo(args.db)
    repo.add_evidence(
        evidence_id=args.evidence_id,
        claim_id=args.claim_id,
        source_type=args.source_type,
        source_ref=args.source_ref,
        adjusted_weight=args.adjusted_weight,
        review_state=args.review_state,
    )
    claim = repo.get_claim(args.claim_id)
    repo.close()
    print(json.dumps(claim["trust_state"], ensure_ascii=False, sort_keys=True))


def cmd_member(args: argparse.Namespace) -> None:
    repo = _repo(args.db)
    repo.set_member_state(
        claim_id=args.claim_id,
        member_id=args.member_id,
        ingestion_state=args.ingestion_state,
        understanding_state=args.understanding_state,
        alignment_opt_out=args.alignment_opt_out,
        alignment_tracking_visibility=args.alignment_tracking_visibility,
    )
    repo.close()
    print(f"{args.claim_id}:{args.member_id}")


def cmd_list(args: argparse.Namespace) -> None:
    repo = _repo(args.db)
    rows = repo.list_claims()
    repo.close()
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


def cmd_watcher(args: argparse.Namespace) -> None:
    repo = _repo(args.db)
    rows = repo.watcher_candidates()
    repo.close()
    compact = [
        {
            "claim_id": row["claim_id"],
            "action": row["recommended_action"],
            "verification_priority": row["verification_priority"],
            "alignment_priority": row["alignment_priority"],
            "trust": row["trust_state"].get("display_status"),
        }
        for row in rows
    ]
    print(json.dumps(compact, ensure_ascii=False, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="commonplacebook")
    sub = parser.add_subparsers(required=True)

    init = sub.add_parser("init")
    init.add_argument("db")
    init.set_defaults(func=cmd_init)

    claim = sub.add_parser("add-claim")
    claim.add_argument("db")
    claim.add_argument("--claim-id", required=True)
    claim.add_argument("--statement", required=True)
    claim.add_argument("--scope", required=True)
    claim.add_argument("--audience", required=True)
    claim.add_argument("--owner", default="system")
    claim.set_defaults(func=cmd_add_claim)

    evidence = sub.add_parser("add-evidence")
    evidence.add_argument("db")
    evidence.add_argument("--evidence-id", required=True)
    evidence.add_argument("--claim-id", required=True)
    evidence.add_argument("--source-type", required=True)
    evidence.add_argument("--source-ref", required=True)
    evidence.add_argument("--adjusted-weight", type=float)
    evidence.add_argument("--review-state", default="unchecked")
    evidence.set_defaults(func=cmd_add_evidence)

    member = sub.add_parser("set-member")
    member.add_argument("db")
    member.add_argument("--claim-id", required=True)
    member.add_argument("--member-id", required=True)
    member.add_argument("--ingestion-state", default="unknown")
    member.add_argument("--understanding-state", default="unknown")
    member.add_argument("--alignment-opt-out", action="store_true")
    member.add_argument("--alignment-tracking-visibility", default="group_aggregate")
    member.set_defaults(func=cmd_member)

    list_cmd = sub.add_parser("list")
    list_cmd.add_argument("db")
    list_cmd.set_defaults(func=cmd_list)

    watcher = sub.add_parser("watcher")
    watcher.add_argument("db")
    watcher.set_defaults(func=cmd_watcher)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
