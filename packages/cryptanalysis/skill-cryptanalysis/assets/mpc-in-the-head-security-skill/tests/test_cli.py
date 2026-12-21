"""Negative-gate and DRAFT smoke tests. Synthetic data are NOT a scheme assessment."""
import copy
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from _common import case_file, digest, safe_name  # noqa: E402
from hash_evidence import collect  # noqa: E402
from validate_manifest import validate  # noqa: E402


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        p = subprocess.run([sys.executable, "-B", str(SCRIPTS / "init_assessment.py"),
                            "--project-root", str(self.root)], check=True, capture_output=True, text=True)
        self.case = Path(p.stdout.strip())
        self.manifest = json.loads((self.case / "assessment_manifest.json").read_text(encoding="utf-8"))

    def artifact(self, name: str, contents: bytes = b"test-evidence") -> dict:
        path = self.case / "evidence" / "design" / name
        path.write_bytes(contents)
        return {"path": path.relative_to(self.case).as_posix(), "sha256": digest(path)}

    def test_empty_draft_never_final(self):
        self.assertEqual([], validate(self.manifest, self.case))
        self.assertTrue(validate(self.manifest, self.case, final=True))
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "validate_manifest.py"),
                            str(self.case / "assessment_manifest.json"), "--final"], capture_output=True, text=True)
        self.assertNotEqual(0, r.returncode)
        out = subprocess.run([sys.executable, "-B", str(SCRIPTS / "render_report.py"),
                              str(self.case / "assessment_manifest.json")], capture_output=True, text=True)
        self.assertEqual(0, out.returncode, out.stderr)
        zh = self.case / "unidentified-mpcith_security_assessment_report_zh.md"
        en = self.case / "unidentified-mpcith_security_assessment_report_en.md"
        self.assertIn("DRAFT", zh.read_text())
        self.assertIn("DRAFT", en.read_text())
        self.assertIn("尚未对具体方案执行安全评估", zh.read_text())

    def test_fake_marker_final_rejected(self):
        m = copy.deepcopy(self.manifest)
        m["assessment_state"] = "FINAL"
        m["algorithm"].update(name="Fake Scheme", version="1", profile_reviewed=True)
        self.artifact("pass.txt", b"PASS\nSCHEME_SECURITY_OK\n")
        errors = validate(m, self.case, final=True)
        self.assertFalse(any("human" in e or "review" in e for e in errors), errors)
        self.assertTrue(any("sources" in e or "source" in e for e in errors))
        self.assertTrue(any("parameter set" in e for e in errors))
        self.assertTrue(any("external" in e or "coverage" in e for e in errors))

    def test_reusing_campaign_log_across_tracks_rejected(self):
        m = copy.deepcopy(self.manifest)
        m["algorithm"].update(name="Synthetic", version="v1", family="PICNIC_LIKE",
                               parameter_sets=[{"id": "param1", "source_anchor": "section 1", "parameters": {"n": 2},
                                                "protocol": {}, "attack_catalog": []}])
        artifact = self.artifact("same.txt")
        common = {"id": "run1", "kind": "deterministic", "runs": 3, "status": "COMPLETE",
                  "scope": "FULL_PARAMETERS", "outcome": "NEGATIVE", "source_anchor": "section 1",
                  "command": ["/bin/true"], "evidence": artifact}
        m["priority_tracks"] = {"param1": {track: {"status": "COMPLETE", "campaigns": [
            {**common, "id": track}], "game": {}} for track in
            ("KEY_FORGERY", "SIGNATURE_FORGERY", "SECURITY_STRENGTH")}}
        errors = validate(m, self.case, final=True)
        self.assertTrue(any("reused across tracks" in e for e in errors), errors)

    def test_evidence_path_traversal_and_symlink_rejected(self):
        payload = self.artifact("legal.txt")
        for invalid in ("../outside", "/etc/passwd", "evidence\\design\\legal.txt", "evidence/../legal.txt"):
            with self.assertRaises(ValueError):
                case_file(self.case, invalid)
        (self.case / "evidence" / "design" / "link.txt").symlink_to(self.root / "outside")
        with self.assertRaises(ValueError):
            case_file(self.case, "evidence/design/link.txt")
        with self.assertRaises(ValueError):
            collect(self.case)
        self.assertEqual(digest(self.case / payload["path"]), payload["sha256"])

    def test_hash_inventory_changes_on_mutation(self):
        ev = self.artifact("stable.txt")
        before = collect(self.case)
        (self.case / ev["path"]).write_text("mutated", encoding="utf-8")
        self.assertNotEqual(before, collect(self.case))

    def test_toy_parameters_cannot_be_relabelled_full(self):
        m = copy.deepcopy(self.manifest)
        m["algorithm"]["parameter_sets"] = [{"id": "full", "source_anchor": "s1",
            "parameters": {"parties": 16, "rounds": 128}, "protocol": {}, "attack_catalog": []}]
        run = {"id": "demo", "kind": "deterministic", "status": "COMPLETE", "runs": 3,
               "scope": "FULL_PARAMETERS", "input_parameters": {"parties": 3, "rounds": 1},
               "outcome": "NEGATIVE", "source_anchor": "s1", "command": ["python3", "toy.py"],
               "evidence": self.artifact("toy.txt")}
        m["priority_tracks"] = {"full": {"KEY_FORGERY": {"status": "COMPLETE", "game": {}, "campaigns": [run]}}}
        self.assertTrue(any("exact full-parameter input" in e for e in validate(m, self.case, final=True)))

    def test_fake_target_verifier_and_missing_quantum_cost_rejected(self):
        m = copy.deepcopy(self.manifest)
        m["algorithm"]["parameter_sets"] = [{"id": "set1", "source_anchor": "s1",
            "parameters": {"parties": 3}, "protocol": {}, "attack_catalog": []}]
        m["priority_tracks"] = {"set1": {"KEY_FORGERY": {"status": "COMPLETE", "game": {
            "type": "KEY_RECOVERY", "target_key_origin": "ATTACKER_CHOSEN",
            "verifier_source": {"path": "/tmp/fake.py", "sha256": "0" * 64},
            "verifier_source_anchor": "line 1", "verifier_command": ["python3", "fake.py"]},
            "campaigns": []}, "SECURITY_STRENGTH": {"status": "COMPLETE", "campaigns": []}}}
        m["tools"] = [{"kind": "EXTERNAL_ATTACK_ESTIMATOR", "parameter_id": "set1",
            "name": "self formula", "version": "v1", "commit": "000", "independent": True,
            "classical_bits": 128, "input_parameters": {"parties": 3}}]
        errors = validate(m, self.case, final=True)
        self.assertTrue(any("target verifier must be linked" in e for e in errors), errors)
        self.assertTrue(any("attacker-chosen key" in e for e in errors), errors)
        self.assertTrue(any("quantum_bits" in e for e in errors), errors)
        self.assertTrue(any("cost_unit" in e for e in errors), errors)

    def test_claimed_proof_and_supplied_code_require_executed_checks(self):
        m = copy.deepcopy(self.manifest)
        m["algorithm"].update(proof_claimed=True, has_implementation=True)
        m["coverage"].update(design="COMPLETE", proof="COMPLETE", code="COMPLETE")
        m["tools"] = [{"kind": "FORMAL_PROOF", "scheme_specific": True,
                       "evidence": self.artifact("merely-installed.txt")},
                      {"kind": "IMPLEMENTATION_AUDIT", "capability": "BUILD_KAT",
                       "scheme_specific": True, "evidence": self.artifact("only-kat.txt")}]
        errors = validate(m, self.case, final=True)
        self.assertTrue(any("formal obligation" in e for e in errors), errors)
        self.assertTrue(any("sanitizer, fuzz" in e for e in errors), errors)

    def test_final_failure_renders_draft_not_final(self):
        m = copy.deepcopy(self.manifest)
        m["assessment_state"] = "FINAL"
        (self.case / "assessment_manifest.json").write_text(json.dumps(m), encoding="utf-8")
        out = subprocess.run([sys.executable, "-B", str(SCRIPTS / "render_report.py"),
                              str(self.case / "assessment_manifest.json")], capture_output=True, text=True)
        self.assertEqual(0, out.returncode, out.stderr)
        self.assertIn("DRAFT", (self.case / "unidentified-mpcith_security_assessment_report_zh.md").read_text())
        self.assertIn("_security_assessment_report_", out.stdout)

    def test_unicode_title_sanitized_without_losing_name(self):
        self.assertEqual("算法名", safe_name("算法名"))
        self.assertEqual("algorithm", safe_name("/algorithm/"))

    CANONICAL_HEADINGS = {
        "zh": [
            "# MPC-in-the-Head 密码算法安全评测报告",
            "# 1. 算法基本信息",
            "## 问题总览", "## 工具使用汇总", "## 评估结论",
            "# 2. 算法设计安全问题及检测工具", "## 设计问题详细记录",
            "# 3. 形式化证明问题及检测工具", "## 形式化证明问题详细记录",
            "# 4. 算法代码安全问题及检测工具", "## 代码问题详细记录",
        ],
        "en": [
            "# MPC-in-the-Head Cryptography Algorithm Security Assessment Report",
            "# 1. Algorithm Basic Information", "## Finding Overview", "## Tool Usage Summary", "## Assessment Conclusion",
            "# 2. Algorithm Design Security Findings and Detection Tools", "## Detailed Design Finding Records",
            "# 3. Formal Proof Security Findings and Detection Tools", "## Detailed Formal-Proof Finding Records",
            "# 4. Algorithm Code Security Findings and Detection Tools", "## Detailed Code Finding Records",
        ],
    }

    def headings(self, text: str) -> list:
        """Numbered heading levels only: the canonical layout is `#`, `# N.`, `## N.M`."""
        return [line for line in text.splitlines() if re.match(r"^#{1,2} ", line)]

    # `***` separates the title block and the four main sections.
    SEPARATOR_AFTER = (0, 1, 4, 6, 8)

    def skeleton(self, text: str) -> list:
        return [line for line in text.splitlines()
                if re.match(r"^#{1,2} ", line) or line.strip() == "***"]

    def expected_skeleton(self, lang: str) -> list:
        out = []
        for index, heading in enumerate(self.CANONICAL_HEADINGS[lang]):
            out.append(heading)
            if index in self.SEPARATOR_AFTER:
                out.append("***")
        return out

    def test_report_and_templates_share_the_canonical_heading_layout(self):
        out = subprocess.run([sys.executable, "-B", str(SCRIPTS / "render_report.py"),
                              str(self.case / "assessment_manifest.json")], capture_output=True, text=True)
        self.assertEqual(0, out.returncode, out.stderr)
        assets = Path(__file__).resolve().parents[1] / "assets"
        for lang in ("zh", "en"):
            rendered = (self.case / f"unidentified-mpcith_security_assessment_report_{lang}.md").read_text(encoding="utf-8")
            self.assertEqual(self.CANONICAL_HEADINGS[lang], self.headings(rendered))
            template = (assets / f"report-template-{lang}.md").read_text(encoding="utf-8")
            self.assertEqual(self.CANONICAL_HEADINGS[lang], self.headings(template))
            # Title is the family title only: no algorithm-name or dash suffix.
            self.assertEqual(self.CANONICAL_HEADINGS[lang][0], rendered.splitlines()[0])
            # Five separators: status block, chapter-1 profile, and before chapters 2, 3 and 4.
            self.assertEqual(self.expected_skeleton(lang), self.skeleton(rendered))
            self.assertEqual(self.CANONICAL_HEADINGS[lang], self.headings(template))
            self.assertEqual(2, sum(1 for line in template.splitlines() if line.strip() == "***"))
            self.assertEqual(5, sum(1 for line in rendered.splitlines() if line.strip() == "***"))

    def test_no_false_positive_stability_marker(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "run_stability_suite.py"),
                                 "--command", "python3 -c 'print(\"PASS\")'", "--workdir", str(self.case),
                                 "--output-dir", str(self.case / "evidence/stability/smoke"),
                                 "--kind", "deterministic", "--runs", "3", "--expect", "PASS"],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        record = json.loads((self.case / "evidence/stability/smoke/stability.json").read_text())
        self.assertEqual("exit/marker is not target-game validation", record["warning"])
        self.assertEqual(3, len({r["seed"] for r in record["records"]}))
        self.assertFalse((self.case / "evidence/stability/smoke/assessment_manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
