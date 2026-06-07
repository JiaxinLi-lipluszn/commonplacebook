import tempfile
import unittest
from pathlib import Path

from commonplacebook.policy import alignment_target_for_members, can_use_record, projection_safe_for_audience
from commonplacebook.store import MemoryRepo
from commonplacebook.trust import adjusted_source_weight, validation_delta
from commonplacebook.watcher import recommended_action


class MemoryRepoTests(unittest.TestCase):
    def make_repo(self):
        tmp = tempfile.TemporaryDirectory()
        repo = MemoryRepo(Path(tmp.name) / "memory.db")
        repo.init_db()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(repo.close)
        return repo

    def test_claim_evidence_updates_trust(self):
        repo = self.make_repo()
        repo.add_claim(
            claim_id="K1",
            statement="A sourced claim",
            scope="seminar",
            audience_id="seminar:S1",
        )
        repo.add_evidence(
            evidence_id="E1",
            claim_id="K1",
            source_type="web_evidence",
            source_ref="paper:example",
            adjusted_weight=1.8,
        )
        claim = repo.get_claim("K1")
        self.assertEqual(claim["trust_state"]["display_status"], "supported")

    def test_web_weight_is_clamped(self):
        self.assertEqual(adjusted_source_weight("web_evidence", 5.0), 2.0)
        self.assertEqual(adjusted_source_weight("web_evidence", 0.2), 1.0)

    def test_model_cross_validation_requires_isolation(self):
        weak = {
            "participants": [{"kind": "model"}, {"kind": "model"}],
            "independence": {"score": 1.0, "model_isolation": True},
            "quality": {"score": 1.0},
        }
        strong = {
            "participants": [{"kind": "model"}, {"kind": "model"}],
            "independence": {
                "score": 1.0,
                "model_isolation": True,
                "context_isolation": True,
                "prompt_isolation": True,
                "retrieval_corpus_isolation": True,
                "blind_answer_before_comparison": True,
            },
            "quality": {"score": 1.0},
        }
        self.assertLessEqual(validation_delta(weak), 0.1)
        self.assertGreater(validation_delta(strong), validation_delta(weak))

    def test_projection_safety_requires_review(self):
        projection = {
            "consent_state": "explicit_approved",
            "owner_review_required": True,
            "reversibility_risk": "low",
            "downstream_use_policy": {"can_reshare": False},
        }
        self.assertFalse(projection_safe_for_audience(projection))
        projection["owner_reviewed_at"] = "now"
        self.assertTrue(projection_safe_for_audience(projection))

    def test_policy_transform_and_audience(self):
        policy = {
            "owner_id": "U1",
            "audience_id": "seminar:S1",
            "purpose": "understanding_report",
            "visibility": "group",
            "consent_state": "explicit_approved",
            "allowed_transforms": {"summarize": True, "quote": False},
        }
        self.assertTrue(
            can_use_record(
                policy,
                actor_id="U2",
                audience_id="seminar:S1",
                purpose="understanding_report",
                transform="summarize",
            )
        )
        self.assertFalse(
            can_use_record(
                policy,
                actor_id="U2",
                audience_id="seminar:S1",
                purpose="understanding_report",
                transform="quote",
            )
        )

    def test_alignment_is_all_authorized_minus_human_opt_out(self):
        target = alignment_target_for_members(["U1", "U2", "U3"], human_opt_out_members=["U2"])
        self.assertEqual(target, ["U1", "U3"])

    def test_watcher_recommends_learning_sync_for_alignment_gap(self):
        claim = {
            "trust_state": {"aggregate_weight": 2.0, "status": "supported"},
            "watch_state": {"alignment_gap": "high", "importance": "high", "uncertainty": "low"},
        }
        self.assertEqual(recommended_action(claim), "schedule_learning_sync")


if __name__ == "__main__":
    unittest.main()
