import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "scripts" / "audit_manifest.py"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AuditManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "sources").mkdir()
        (self.root / "formal").mkdir()
        (self.root / "logs").mkdir()
        source = self.root / "sources" / "paper.txt"
        formal = self.root / "formal" / "proof.v"
        log = self.root / "logs" / "proof.log"
        source.write_text("paper", encoding="utf-8")
        formal.write_text("Theorem t : True.", encoding="utf-8")
        log.write_text("proved", encoding="utf-8")
        self.data = {
            "schema_version": 3,
            "analysis_state": "FINAL",
            "case_name": "test",
            "source_documents": [{"id": "paper", "path": "sources/paper.txt", "sha256": digest(source), "role": "primary paper", "acquired_at": "2026-09-15"}],
            "reader_summary": {"overall_verdict": "SUPPORTED", "overall_assessment": "The test target is supported.", "paper_claim_support": "SUPPORTED", "algorithm_spec_verdict": "NO_DEFECT_ESTABLISHED", "construction_verdict": "NO_BREAK_ESTABLISHED", "implementation_verdict": "NOT_ASSESSED", "blocking_obligations": [], "security_levels": []},
            "obligations": [{
                "id": "T1", "paper_claim": "True", "formal_target": "True", "finding": "The target was proved.",
                "source": {"document_ids": ["paper"], "locations": ["line 1"]}, "criticality": "CRITICAL",
                "tool_id": "rocq", "status": "VERIFIED", "assumptions": [], "formal_files": ["formal/proof.v"], "logs": ["logs/proof.log"],
                "evidence_type": "FORMAL_PROOF", "affected_layer": "PROOF", "issue_class": "NONE", "exploitability": "NOT_APPLICABLE",
                "impact": "The sample obligation is supported.", "repair": "No repair required.",
                "run": {"argv": ["rocq", "compile", "formal/proof.v"], "cwd": ".", "exit_code": 0, "started_at": "2026-09-15T00:00:00Z", "elapsed_seconds": 0.1, "tool_version": "9.2", "environment_id": "test", "result_summary": "proved", "remaining_obligations": [], "input_sha256": {"formal/proof.v": digest(formal)}, "log_sha256": {"logs/proof.log": digest(log)}}
            }]
        }

    def tearDown(self):
        self.temp.cleanup()

    def run_audit(self, data, mode="final"):
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        return subprocess.run([sys.executable, str(AUDIT), "--mode", mode, str(manifest)], capture_output=True, text=True)

    def test_valid_final_manifest_passes(self):
        self.assertEqual(self.run_audit(self.data).returncode, 0)

    def test_verified_not_run_is_rejected(self):
        self.data["obligations"][0]["evidence_type"] = "NOT_RUN"
        self.assertNotEqual(self.run_audit(self.data).returncode, 0)

    def test_parent_path_is_rejected(self):
        self.data["obligations"][0]["formal_files"] = ["../outside.v"]
        self.assertNotEqual(self.run_audit(self.data).returncode, 0)

    def test_in_progress_is_rejected(self):
        self.data["analysis_state"] = "IN_PROGRESS"
        self.assertNotEqual(self.run_audit(self.data).returncode, 0)

    def test_unknown_tool_is_rejected(self):
        self.data["obligations"][0]["tool_id"] = "not-a-real-verifier"
        self.assertNotEqual(self.run_audit(self.data).returncode, 0)

    def test_hash_mismatch_is_rejected(self):
        self.data["obligations"][0]["run"]["log_sha256"]["logs/proof.log"] = "0" * 64
        self.assertNotEqual(self.run_audit(self.data).returncode, 0)

    def test_issue_class_typo_is_rejected(self):
        self.data["obligations"][0]["issue_class"] = "NOEN"
        self.assertNotEqual(self.run_audit(self.data).returncode, 0)

    def test_legacy_is_migration_only(self):
        legacy = {"case_name": "old", "source_documents": [], "obligations": []}
        self.assertEqual(self.run_audit(legacy, "migration").returncode, 0)
        self.assertNotEqual(self.run_audit(legacy, "final").returncode, 0)


if __name__ == "__main__":
    unittest.main()
