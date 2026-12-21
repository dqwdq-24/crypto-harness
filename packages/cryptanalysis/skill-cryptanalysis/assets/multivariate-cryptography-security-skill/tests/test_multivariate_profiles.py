"""Synthetic CLI regressions for multivariate v2 profiles and legacy UOV v1.

Fake source/logs exercise schema gates, NOT cryptanalytic validity or certification.
"""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1]
VALIDATOR = SKILL / "scripts" / "validate_manifest.py"
RENDERER = SKILL / "scripts" / "render_report.py"
ANCHOR = {"source_file": "source-spec.txt", "locator": "section 4.2",
          "claim": "synthetic target specification"}


def legacy_fixture():
    """Reuse the existing self-contained evidence fixture without collecting its tests."""
    source = Path(__file__).with_name("test_validate_manifest.py")
    spec = importlib.util.spec_from_file_location("legacy_multivariate_test_fixture", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixture = module.ManifestTests(methodName="test_valid_final")
    fixture.setUp()
    return fixture


def run_cli(script, manifest, *options):
    return subprocess.run([sys.executable, str(script), str(manifest), *map(str, options)],
                          capture_output=True, text=True)


class MultivariateProfilesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.case = Path(temp.name)
        self.path = self.case / "assessment_manifest.json"

    def validate(self, data, *, final=False):
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return run_cli(VALIDATOR, self.path, *(["--final"] if final else []))

    def render(self, data):
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        output = self.case / "reports"
        response = run_cli(RENDERER, self.path, "--output-dir", output)
        self.assertEqual(response.returncode, 0, response.stderr)
        reports = {}
        emitted = [Path(line) for line in response.stdout.splitlines() if line.endswith(".md")]
        self.assertEqual(len(emitted), 2, response.stdout)
        for language in ("zh", "en"):
            candidates = [path for path in emitted if path.name.endswith(f"_{language}.md")]
            self.assertEqual(len(candidates), 1, response.stdout)
            self.assertEqual(candidates[0].resolve().parent, output.resolve())
            reports[language] = candidates[0].read_text(encoding="utf-8")
        return reports

    @staticmethod
    def draft(family, primitive, game):
        if primitive == "SIGNATURE":
            tracks = ("KEY_FORGERY", "SIGNATURE_FORGERY", "SECURITY_STRENGTH")
        elif primitive == "KEM":
            tracks = ("KEY_RECOVERY", "KEM_CHALLENGE", "SECURITY_STRENGTH")
        else:
            tracks = ("KEY_RECOVERY", "PKE_CHALLENGE", "SECURITY_STRENGTH")
        return {"schema_version": 2, "assessment_state": "DRAFT",
                "algorithm": {"name": "Synthetic-" + family, "family": family,
                              "primitive": primitive, "profile": {
                                  "family": family, "primitive": primitive, "scheme": family}},
                "parameter_sets": [{"id": "case-set", "field_q": 256, "variables": 156,
                                    "equations": 44, "structure_profile": {"name": family},
                                    "priority_tracks": [{"track": track, "status": "PENDING",
                                                         "game": {"type": "KEY_RECOVERY" if track in
                                                                  ("KEY_FORGERY", "KEY_RECOVERY") else game}}
                                                        for track in tracks]}],
                "findings": [], "scope": {"design": True, "proof": False, "code": False},
                "ratings": {"design": "PENDING", "proof": "NOT_APPLICABLE",
                            "code": "NOT_APPLICABLE", "overall": "PENDING"}}

    def test_v1_uov_final_stays_strict_and_does_not_inherit_v2_profiles(self):
        legacy = legacy_fixture()
        self.addCleanup(legacy.doCleanups)
        self.assertIn("VALID FINAL", legacy.invoke().stdout)
        legacy.manifest["algorithm"]["family"] = "RAINBOW"
        rejected = legacy.invoke()
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("algorithm.family", rejected.stderr)
        legacy.manifest["algorithm"]["family"] = "UOV"
        legacy.manifest["parameter_sets"][0]["security_strength"]["attacks"].pop()
        self.assertIn("WEDGE_PRODUCT", legacy.invoke().stderr,
                      "v1 must retain its original UOV-specific attack gate")

    def test_v2_all_five_families_allow_incomplete_draft_only(self):
        variants = (("RAINBOW", "SIGNATURE", "EUF_CMA"),
                    ("MAYO", "SIGNATURE", "SUF_CMA"),
                    ("HFE", "KEM", "IND_CPA_KEM"),
                    ("GEMSS", "SIGNATURE", "EUF_CMA"),
                    ("OTHER_MULTIVARIATE", "PKE", "IND_CCA_PKE"))
        for family, primitive, game in variants:
            with self.subTest(family=family, primitive=primitive):
                data = self.draft(family, primitive, game)
                accepted = self.validate(data)
                self.assertEqual(accepted.returncode, 0, accepted.stderr)
                self.assertIn("VALID IN_PROGRESS", accepted.stdout)
                final = self.validate(data, final=True)
                self.assertNotEqual(final.returncode, 0, "incomplete data must never validate FINAL")
                reports = self.render(data)
                for lang, text in reports.items():
                    self.assertIn(data["algorithm"]["name"], text)
                    self.assertIn("DRAFT", text)
                    self.assertIn(primitive, text)
                    self.assertIn(game, text)
                    self.assertNotIn("油变量", text)
                    self.assertNotIn("醋变量", text)
                    self.assertNotIn("Oil o", text)
                    self.assertNotIn("Vinegar v", text)

    def test_kem_and_pke_reports_show_correct_track_and_selected_game(self):
        for primitive, family, game, present, absent in (
                ("KEM", "HFE", "IND_CPA_KEM", "KEM Challenge", "PKE Challenge"),
                ("PKE", "OTHER_MULTIVARIATE", "IND_CCA_PKE", "PKE Challenge", "KEM Challenge")):
            with self.subTest(primitive=primitive):
                reports = self.render(self.draft(family, primitive, game))
                english, chinese = reports["en"], reports["zh"]
                self.assertIn("Key Recovery", english)
                self.assertIn(present, english)
                self.assertNotIn(absent, english)
                self.assertNotIn("Key Forgery", english)
                self.assertNotIn("Signature Forgery", english)
                self.assertIn(game, english)
                self.assertIn(game, chinese)
                self.assertNotIn("油醋", chinese)
                self.assertNotIn("油变量", chinese)
                self.assertNotIn("醋变量", chinese)

    def test_missing_or_mismatched_profile_and_other_family_guards_block_final(self):
        for family in ("RAINBOW", "MAYO", "HFE", "GEMSS", "OTHER_MULTIVARIATE"):
            with self.subTest(family=family):
                legacy = legacy_fixture()
                self.addCleanup(legacy.doCleanups)
                data = legacy.manifest
                data["schema_version"] = 2
                data["algorithm"].update({"family": family, "primitive": "SIGNATURE"})
                missing = legacy.invoke()
                self.assertNotEqual(missing.returncode, 0)
                self.assertIn("algorithm.profile", missing.stderr)
                data["algorithm"]["profile"] = {"family": family, "primitive": "KEM",
                                                   "scheme": "synthetic profile", "source_anchor": ANCHOR}
                mismatch = legacy.invoke()
                self.assertNotEqual(mismatch.returncode, 0)
                self.assertIn("algorithm.profile.primitive", mismatch.stderr)
                if family == "OTHER_MULTIVARIATE":
                    data["algorithm"]["profile"]["primitive"] = "SIGNATURE"
                    other = legacy.invoke()
                    self.assertNotEqual(other.returncode, 0)
                    self.assertIn("algorithm.profile.structure_invariant", other.stderr)
                    self.assertIn("algorithm.profile.family_attack_catalog", other.stderr)

    def test_unsupported_family_primitive_pair_is_not_certifiable(self):
        legacy = legacy_fixture()
        self.addCleanup(legacy.doCleanups)
        data = legacy.manifest
        data["schema_version"] = 2
        data["algorithm"].update({"family": "MAYO", "primitive": "KEM",
                                   "profile": {"family": "MAYO", "primitive": "KEM",
                                               "scheme": "synthetic", "source_anchor": ANCHOR}})
        response = legacy.invoke()
        self.assertNotEqual(response.returncode, 0)
        self.assertIn("primitive is not supported", response.stderr)

    def make_final(self, primitive):
        """Adapt existing hashed mock evidence to the independent v2 KEM/PKE gate."""
        legacy = legacy_fixture()
        self.addCleanup(legacy.doCleanups)
        data = legacy.manifest
        family = "HFE"
        legacy.source.write_text(f"Synthetic {family} {primitive} specification v2\n", encoding="utf-8")
        data["sources"][0]["sha256"] = hashlib.sha256(legacy.source.read_bytes()).hexdigest()
        data["schema_version"] = 2
        data["algorithm"].update({
            "family": family, "primitive": primitive, "name": f"Synthetic-{family}-{primitive}",
            "profile": {"family": family, "primitive": primitive,
                        "scheme": f"Synthetic-{family}-{primitive}", "source_anchor": ANCHOR}})
        param = data["parameter_sets"][0]
        param.pop("v")
        param.pop("o")
        param["id"] = f"hfe-{primitive.lower()}"
        param["variables"] = 156
        param["equations"] = 44
        param["structure_profile"] = {"name": "source-derived HFE polynomial",
                                      "source_anchor": ANCHOR}
        challenge_track = "KEM_CHALLENGE" if primitive == "KEM" else "PKE_CHALLENGE"
        challenge_game = "IND_CCA_KEM" if primitive == "KEM" else "IND_CCA_PKE"
        for track, name in zip(param["priority_tracks"],
                               ("KEY_RECOVERY", challenge_track, "SECURITY_STRENGTH")):
            track.update({"track": name, "objective": name, "parameter_id": param["id"],
                          "game": {"type": "KEY_RECOVERY" if name == "KEY_RECOVERY" else challenge_game,
                                   "oracle": "target-key challenge oracle", "challenge_binding": "target ciphertext and key",
                                   "source_anchor": ANCHOR, "evidence": [legacy.evidence()]},
                          "challenge_source_anchor": ANCHOR,
                          "challenge_evidence": [legacy.evidence()]})
        names = ("DIRECT_MQ_BOOLEANSOLVE", "STRUCTURAL_KEY_RECOVERY",
                 "CIPHERTEXT_CHALLENGE", "HFE_HIDDEN_POLYNOMIAL")
        strength = param["security_strength"]
        attacks = strength["attacks"][:4]
        strength["attacks"] = attacks
        strength["attack_catalog"] = list(names)
        inputs = {"q": 256, "n": 156, "m": 44, "family": family,
                  "primitive": primitive, "parameter_id": param["id"]}
        tool = strength["external_tools"][0]
        tool["input_parameters"] = inputs.copy()
        for record in tool["run_records"]:
            record["input_parameters"] = inputs.copy()
        for entry, name in zip(attacks, names):
            entry.update({"name": name, "attack_family": name})
            for record in entry["campaign"]["run_records"]:
                record["input_parameters"] = inputs.copy()
        output_path = legacy.case / tool["output_log"]
        output = {**inputs, "classical": {"cost_bits": 128,
                                          "model": "field operations in distinct classical/quantum model"},
                  "quantum": {"cost_bits": 64,
                              "model": "field operations in distinct classical/quantum model"},
                  "attack_costs": {name: {"classical": 128, "quantum": 64} for name in names}}
        output_path.write_text(json.dumps(output), encoding="utf-8")
        legacy.hashes[tool["output_log"]] = hashlib.sha256(output_path.read_bytes()).hexdigest()
        tool["output_sha256"] = legacy.hashes[tool["output_log"]]
        tool["run_records"][0]["output_sha256"] = tool["output_sha256"]
        return legacy

    def test_synthetic_v2_kem_pke_valid_final_and_game_input_tampering(self):
        for primitive in ("KEM", "PKE"):
            with self.subTest(primitive=primitive):
                legacy = self.make_final(primitive)
                data = legacy.manifest
                baseline = legacy.invoke()
                self.assertEqual(baseline.returncode, 0, baseline.stderr)
                self.assertIn("VALID FINAL", baseline.stdout)
                tracks = data["parameter_sets"][0]["priority_tracks"]
                previous = tracks[1]["game"]["type"]
                tracks[1]["game"]["type"] = "EUF_CMA"
                wrong_game = legacy.invoke()
                self.assertNotEqual(wrong_game.returncode, 0)
                self.assertIn("game.type", wrong_game.stderr)
                tracks[1]["game"]["type"] = previous
                tool = data["parameter_sets"][0]["security_strength"]["external_tools"][0]
                tool["input_parameters"]["primitive"] = "SIGNATURE"
                mismatched = legacy.invoke()
                self.assertNotEqual(mismatched.returncode, 0)
                self.assertIn("input_parameters.primitive", mismatched.stderr)
                tool["input_parameters"]["primitive"] = primitive
                self.assertEqual(legacy.invoke().returncode, 0)


if __name__ == "__main__":
    unittest.main()
