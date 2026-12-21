"""Structural negative tests; no cryptographic evaluation or fabricated FINAL fixture."""
import copy
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
for _module_name in ("_common", "hash_evidence", "init_assessment", "validate_manifest", "render_report"):
    sys.modules.pop(_module_name, None)
from _common import TRACKS, digest
from hash_evidence import collect
from init_assessment import template
from validate_manifest import validate, stability_valid


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.case = self.root / "case"
        (self.case / "evidence").mkdir(parents=True)
        self.source = self.root / "target-source.txt"
        self.source.write_text("Synthetic source placeholder; NOT a cryptographic scheme.\n", encoding="utf-8")

    def evidence(self, name="evidence/log.txt", content="diagnostic only"):
        p = self.case / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"path": name, "sha256": digest(p)}

    def manifest(self, route="KEM", claims=None):
        src = {"path": str(self.source), "sha256": digest(self.source), "anchor": "line 1",
               "kind": "SPECIFICATION"}
        m = template("Synthetic incomplete fixture", route, [src])
        m["assessment_state"] = "FINAL"
        m["algorithm"].update({"family": "UNSPECIFIED_TEST_RELATION", "version": "test-only",
                               "claimed_games": claims if claims is not None else
                               (["IND-CCA"] if route.endswith("KEM") else ["AKE_KEY_IND"])})
        m["algorithm"]["security_goals"] = list(m["algorithm"]["claimed_games"])
        p = {"id": "test-set", "source_anchor": "line 1", "parameters": {"n": 1},
             "mechanism": {x: "test-only" for x in ("keygen", "encap", "decap", "rejection", "kdf",
                                                      "acceptance", "session", "transcript", "authentication",
                                                      "combination")}, "attack_catalog": []}
        m["algorithm"]["parameter_sets"] = [p]
        m["priority_tracks"] = {"test-set": {key: {"status": "PENDING", "campaigns": [], "game": {}}
                                                for key in TRACKS[route]}}
        m["correctness_dfr"] = {"test-set": {}}
        return m

    def issues(self, m):
        return "\n".join(validate(m, self.case, final=True))

    def test_empty_draft_cannot_pass_final(self):
        m = template("", "KEM", [])
        self.assertEqual(validate(m, self.case), [])
        self.assertIn("explicit FINAL", self.issues(m))

    def test_wrong_route_and_track_rejected(self):
        m = self.manifest()
        m["algorithm"]["route"] = "AKE"
        self.assertIn("wrong priority track route", self.issues(m))
        m["algorithm"]["route"] = "PKE"
        self.assertIn("route must be", self.issues(m))

    def test_game_claim_mismatch_rejected(self):
        m = self.manifest(claims=["IND-CCA", "AKE_KEY_IND"])
        self.assertIn("supported IND-CPA/IND-CCA", self.issues(m))
        m = self.manifest()
        m["priority_tracks"]["test-set"]["CHALLENGE_ATTACK"]["game"]["type"] = "IND-CPA"
        self.assertIn("target KEM game mismatch", self.issues(m))

    def test_cca_forbidden_challenge_and_overbroad_ban(self):
        m = self.manifest()
        game = m["priority_tracks"]["test-set"]["CHALLENGE_ATTACK"]["game"]
        game.update({"type": "IND-CCA", "oracle_model": "DECAPS_RESTRICTED",
                     "challenge_query_policy": "SEMANTICALLY_EQUIVALENT_FORBIDDEN"})
        self.assertIn("missing or overbroad", self.issues(m))
        game["challenge_query_policy"] = "SOURCE_DEFINED_EQUIVALENCE_FORBIDDEN"
        self.assertIn("exact source-defined equivalence rule", self.issues(m))
        game.update({"equivalence_rule": "source rule", "equivalence_source_anchor": "line 1",
                     "equivalence_evidence": self.evidence()})
        self.assertNotIn("exact source-defined equivalence rule", self.issues(m))
        game["challenge_query_policy"] = "EXACT_BYTES_FORBIDDEN"
        game["oracle_model"] = "DECAPS_CHALLENGE_ALLOWED"
        self.assertIn("missing or overbroad", self.issues(m))

    def test_ake_freshness_partner_reveal_and_separate_goals(self):
        m = self.manifest("AKE", ["AKE_KEY_IND", "ENTITY_AUTHENTICATION"])
        game = m["priority_tracks"]["test-set"]["SESSION_ATTACK"]["game"]
        game.update({"type": "SESSION_ATTACK", "test_only_fresh": True,
                     "partner_reveal_allowed": True, "covered_goals": ["AKE_KEY_IND"]})
        issues = self.issues(m)
        self.assertIn("partner Reveal forbidden", issues)
        self.assertIn("all claimed AKE authentication/FS/KCI goals", issues)
        self.assertIn("separate campaign", issues)

    def test_fs_and_kci_missing_leakage_rules(self):
        m = self.manifest("AKE", ["AKE_KEY_IND", "FORWARD_SECRECY", "KCI"])
        issues = self.issues(m)
        self.assertIn("post-completion corruption", issues)
        self.assertIn("KCI corruption model", issues)
        self.assertIn("ephemeral secrecy and erasure", issues)

    def test_hybrid_downgrade_and_one_good_assumptions(self):
        m = self.manifest("HYBRID_KEM")
        a = m["algorithm"]
        a["hybrid_components"] = [{"id": "pq", "type": "KEM", "version": "v1", "source_anchor": "p1"},
                                  {"id": "classical", "type": "DH", "version": "v1", "source_anchor": "p2"}]
        a["combiner"] = {"kdf": "HKDF", "one_good_component_claimed": True,
                         "negotiation_authenticated": False, "silent_fallback_allowed": True}
        issues = self.issues(m)
        self.assertIn("silent fallback", issues)
        self.assertIn("one-good-component", issues)
        self.assertIn("hybrid composition analysis required", issues)

    def test_source_inventory_cannot_hide_proof_and_code(self):
        m = self.manifest()
        m["sources"].append({"path": str(self.source), "sha256": digest(self.source),
                             "anchor": "line 1", "kind": "IMPLEMENTATION"})
        self.assertIn("proof/code applicability must match typed source inventory", self.issues(m))
        m["algorithm"]["has_implementation"] = True
        self.assertNotIn("proof/code applicability must match typed source inventory", self.issues(m))

    def test_fixed_hybrid_suite_does_not_require_negotiation(self):
        m = self.manifest("HYBRID_KEM")
        comb = m["algorithm"]["combiner"] = {"negotiation_mode": "NONE_FIXED_SUITE",
            "fixed_suite_source_anchor": "line 1", "silent_fallback_allowed": False}
        self.assertNotIn("hybrid suite negotiation model must be source-derived", self.issues(m))
        self.assertNotIn("hybrid negotiation downgrade path not excluded", self.issues(m))
        comb["negotiation_mode"] = "NEGOTIATED"
        self.assertIn("hybrid negotiation downgrade path not excluded", self.issues(m))

    def test_cca_may_cover_cpa_only_with_sourced_implication(self):
        m = self.manifest(claims=["IND-CPA", "IND-CCA"])
        self.assertIn("CPA implication from CCA", self.issues(m))
        m["algorithm"]["game_implication_source_anchor"] = "test-only identical challenge"
        self.assertNotIn("CPA implication from CCA", self.issues(m))
        self.assertNotIn("KEM requires supported", self.issues(m))

    def test_dfr_zero_not_inferred_from_tests(self):
        m = self.manifest()
        m["correctness_dfr"]["test-set"] = {"claim": "ZERO_PROVEN",
            "status": "COMPLETE", "source_anchor": "line 1", "input_parameters": {"n": 1},
            "honest_evidence": self.evidence("evidence/honest.txt"),
            "adversarial_evidence": self.evidence("evidence/adversarial.txt"),
            "failure_observability": "untested", "bound_method": "100 KATs passed"}
        self.assertIn("mathematical DFR bound", self.issues(m))

    def test_source_mutation_invalidates_hash_and_symlink_evidence_rejected(self):
        m = self.manifest()
        self.source.write_text("different bytes", encoding="utf-8")
        self.assertIn("actual file/hash", self.issues(m))
        self.source.write_text("Synthetic source placeholder; NOT a cryptographic scheme.\n", encoding="utf-8")
        link = self.case / "evidence" / "alias.txt"
        link.symlink_to(self.source)
        with self.assertRaises(ValueError):
            collect(self.case)

    def test_report_embeds_hash_checked_reproduction_source(self):
        m = self.manifest()
        src = self.evidence("repro/DESIGN-001/reproducer.py", "print('synthetic')\n")
        finding = {"id": "DESIGN-001", "repro": {"source": src, "command": ["python3", "reproducer.py"]}}
        m["findings"]["design"].append(finding)
        report = __import__("render_report").render(m, "en", self.issues(m).splitlines(), self.case)
        self.assertIn("print('synthetic')", report)
        self.assertIn("### DESIGN-001", report)
        (self.case / src["path"]).write_text("tampered", encoding="utf-8")
        report = __import__("render_report").render(m, "en", self.issues(m).splitlines(), self.case)
        self.assertNotIn("print('synthetic')", report)
        self.assertIn("PENDING: missing or unsafe", report)

    def test_report_uses_canonical_heading_taxonomy(self):
        """The generated reports must use the canonical H1/H2/H3 layout in both languages."""
        m = self.manifest()
        errors = self.issues(m).splitlines()
        expected = {
            "zh": ["# 后量子密钥交换安全评测报告", "# 1. 算法基本信息",
                   "## 问题总览", "## 工具使用汇总", "## 评估结论",
                   "# 2. 算法设计安全问题及检测工具", "## 设计问题详细记录",
                   "# 3. 形式化证明问题及检测工具", "## 形式化证明问题详细记录",
                   "# 4. 算法代码安全问题及检测工具", "## 代码问题详细记录"],
            "en": ["# Post-Quantum Key Exchange Security Assessment Report", "# 1. Algorithm Basic Information",
                   "## Finding Overview", "## Tool Usage Summary", "## Assessment Conclusion",
                   "# 2. Algorithm Design Security Findings and Detection Tools", "## Detailed Design Finding Records",
                   "# 3. Formal Proof Security Findings and Detection Tools", "## Detailed Formal-Proof Finding Records",
                   "# 4. Algorithm Code Security Findings and Detection Tools", "## Detailed Code Finding Records"],
        }
        render_report = __import__("render_report")
        for lang in ("zh", "en"):
            report = render_report.render(m, lang, errors, self.case)
            lines = report.splitlines()
            positions = []
            for heading in expected[lang]:
                self.assertIn(heading, lines)
                positions.append(lines.index(heading))
            self.assertEqual(positions, sorted(positions), f"{lang}: canonical heading order")
            for line in lines:
                if line.startswith("#"):
                    self.assertNotIn(" / ", line, f"{lang}: merged bilingual heading {line!r}")
            self.assertEqual(sum(line.strip() == "***" for line in lines), 5)

    def test_report_downgrades_claimed_final_and_synchronizes_sections(self):
        m = self.manifest()
        p = self.case / "assessment_manifest.json"
        p.write_text(json.dumps(m), encoding="utf-8")
        run = subprocess.run([sys.executable, str(SCRIPTS / "render_report.py"), str(p)],
                             text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
        contents = []
        for lang in ("zh", "en"):
            report = next(self.case.glob(f"*_security_assessment_report_{lang}.md"))
            data = report.read_text(encoding="utf-8")
            contents.append(data)
            self.assertIn("{DRAFT / PENDING VERIFICATION | FINAL}" if lang == "en" else "{DRAFT / 待验证 | FINAL}", data)
            self.assertIn("# 4. " + ("算法代码安全问题及检测工具" if lang == "zh" else "Algorithm Code Security Findings and Detection Tools"), data)
        self.assertNotEqual(contents[0], contents[1])
        run_again = subprocess.run([sys.executable, str(SCRIPTS / "render_report.py"), str(p), "--force"],
                                   text=True, capture_output=True, check=False)
        self.assertEqual(run_again.returncode, 0, run_again.stderr)
        self.assertIn("_security_assessment_report_", run_again.stdout)

    def test_hash_inventory_rejects_symlink_root(self):
        second = self.root / "second-case"
        second.mkdir()
        (second / "evidence").symlink_to(self.case / "evidence", target_is_directory=True)
        with self.assertRaises(ValueError):
            collect(second)

    def test_stability_marker_is_diagnostic_not_crypto_predicate(self):
        cmd = shlex.join([sys.executable, "-c", 'print("SUCCESS")'])
        args = [sys.executable, str(SCRIPTS / "run_stability_suite.py"), "--command", cmd,
                "--workdir", str(self.case), "--kind", "deterministic", "--runs", "3",
                "--output-dir", str(self.case / "evidence" / "stability" / "unit-test"),
                "--expect", "SUCCESS"]
        run = subprocess.run(args, text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
        state = json.loads((self.case / "evidence" / "stability" / "unit-test" / "stability.json").read_text())
        self.assertEqual(len({x["seed"] for x in state["records"]}), 3)
        self.assertIn("not target-game validation", state["warning"])
        ref = {"path": "evidence/stability/unit-test/stability.json",
               "sha256": digest(self.case / "evidence/stability/unit-test/stability.json")}
        self.assertTrue(stability_valid(self.case, ref, "deterministic", 3))
        (self.case / state["records"][0]["log"]).write_text("tampered", encoding="utf-8")
        self.assertFalse(stability_valid(self.case, ref, "deterministic", 3))

    def test_renderer_rejects_unsafe_output_and_symlink_overwrite(self):
        m = self.manifest()
        manifest = self.case / "assessment_manifest.json"
        manifest.write_text(json.dumps(m), encoding="utf-8")
        cli = [sys.executable, str(SCRIPTS / "render_report.py"), str(manifest)]
        outside = subprocess.run(cli + ["--output-dir", str(self.root)],
                                 text=True, capture_output=True, check=False)
        self.assertNotEqual(outside.returncode, 0)
        first = subprocess.run(cli, text=True, capture_output=True, check=False)
        self.assertEqual(first.returncode, 0, first.stderr)
        zh = next(self.case.glob("*_security_assessment_report_zh.md"))
        zh.unlink()
        victim = self.root / "never-overwrite.txt"
        victim.write_text("original", encoding="utf-8")
        zh.symlink_to(victim)
        forced = subprocess.run(cli + ["--force"], text=True, capture_output=True, check=False)
        self.assertNotEqual(forced.returncode, 0)
        self.assertEqual(victim.read_text(encoding="utf-8"), "original")

    def test_initializer_rejects_parent_symlink(self):
        (self.root / ".pq-key-exchange").symlink_to(self.case, target_is_directory=True)
        cli = [sys.executable, str(SCRIPTS / "init_assessment.py"), "--project-root", str(self.root)]
        run = subprocess.run(cli, text=True, capture_output=True, check=False)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("symlinked case directory", run.stderr)

    def test_initializer_rejects_overwrite_and_unicode_name(self):
        args = [sys.executable, str(SCRIPTS / "init_assessment.py"), "--project-root", str(self.root),
                "--name", "后量子密钥交换", "--route", "HYBRID_AKE"]
        first = subprocess.run(args, text=True, capture_output=True, check=False)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("后量子密钥交换", first.stdout)
        second = subprocess.run(args, text=True, capture_output=True, check=False)
        self.assertNotEqual(second.returncode, 0)


if __name__ == "__main__":
    unittest.main()
