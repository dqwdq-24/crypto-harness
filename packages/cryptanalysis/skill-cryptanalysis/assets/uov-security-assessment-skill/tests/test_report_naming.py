"""CLI contract for case-local, algorithm-specific bilingual report filenames.

These intentionally incomplete synthetic manifests must remain DRAFT; they are not
cryptanalytic evidence or a request for FINAL assessment certification. The
renderer no longer invokes validate_manifest.py: the status marker is the fixed
template placeholder and the stderr channel stays empty.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


RENDERER = Path(__file__).resolve().parents[1] / "scripts" / "render_report.py"
GENERIC = {"security_assessment_report_zh.md", "security_assessment_report_en.md"}


class ReportNamingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def render_case(self, algorithm_name, case_id):
        case = self.root / case_id
        case.mkdir()
        manifest = case / "assessment_manifest.json"
        # Deliberately incomplete: the renderer must still produce usable
        # reports and must never let a filename escape the case directory.
        manifest.write_text(json.dumps({
            "assessment_state": "DRAFT",
            "algorithm": {"name": algorithm_name, "family": "UOV"},
            "scope": {"design": True, "proof": False, "code": False},
            "findings": [],
            "ratings": {"design": "PENDING", "proof": "NOT_APPLICABLE",
                        "code": "NOT_APPLICABLE", "overall": "PENDING"},
        }, ensure_ascii=False), encoding="utf-8")
        output = case / "reports"
        result = subprocess.run([sys.executable, str(RENDERER), str(manifest),
                                 "--output-dir", str(output)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "", "renderer must not emit validator noise on stderr")
        reports = list(output.glob("*.md"))
        self.assertEqual(len(reports), 2, (reports, result.stdout, result.stderr))
        self.assertFalse({p.name for p in reports} & GENERIC)
        self.assertEqual(set(case.rglob("*.md")), set(reports),
                         "unexpected report outside the selected output directory")
        self.assertEqual({p.resolve().parent for p in reports}, {output.resolve()})
        by_lang = {}
        for report in reports:
            self.assertTrue(os.path.commonpath([str(report.resolve()), str(case.resolve())]) == str(case.resolve()))
            match = re.fullmatch(r"(.+)_(zh|en)\.md", report.name)
            self.assertIsNotNone(match, report.name)
            base, lang = match.groups()
            self.assertTrue(base)
            self.assertTrue(all(ch.isalnum() or ch in "_-" for ch in base),
                            f"unsafe filename component: {base!r}")
            self.assertNotIn(lang, by_lang)
            contents = report.read_text(encoding="utf-8")
            if not any(ch in "\r\n" for ch in algorithm_name):
                self.assertIn(algorithm_name, contents)
            self.assertIn("{DRAFT", contents, "fixed status placeholder must be present")
            by_lang[lang] = base
        self.assertEqual(set(by_lang), {"zh", "en"})
        self.assertEqual(by_lang["zh"], by_lang["en"],
                         "both translations must use exactly the same algorithm base")
        return by_lang["en"]

    def test_latin_algorithm_names_are_recognizable_not_generic(self):
        plain_uov = self.render_case("UOV", "uov")
        variant = self.render_case("UOV-variant-III", "variant")
        self.assertIn("uov", plain_uov.casefold())
        self.assertRegex(variant.casefold(), r"uov[-_]*variant[-_]*iii")
        self.assertNotEqual(plain_uov, variant)

    def test_unicode_algorithm_names_are_preserved_or_deterministically_identified(self):
        names = ("油醋签名", "UOV扩展签名")
        bases = [self.render_case(name, f"unicode-{i}") for i, name in enumerate(names)]
        for name, base in zip(names, bases):
            # An ASCII-only slug may use a digest when Unicode has no Latin
            # transliteration; an implementation can instead retain CJK text.
            digest = hashlib.sha256(name.encode("utf-8")).hexdigest()
            self.assertTrue(name in base or digest[:8] in base.lower(),
                            f"Unicode algorithm must be identifiable: {name!r}, {base!r}")
        self.assertNotEqual(*bases, "distinct Unicode names must not collapse")
        self.assertEqual(bases[0], self.render_case(names[0], "unicode-repeat"),
                         "the same manifest name must produce a stable filename")

    def test_traversal_and_special_name_collisions_cannot_escape_or_merge(self):
        dangerous = self.render_case("../danger", "traversal")
        self.assertNotIn("..", dangerous)
        self.assertIn("danger", dangerous.casefold())
        self.assertFalse(list(self.root.glob("*danger*.md")))
        names = ("A/B", "A\\B", "A?B", "A\u000aB", "A\u202eB")
        bases = [self.render_case(name, f"special-{i}") for i, name in enumerate(names)]
        self.assertEqual(len(set(bases)), len(names),
                         "different unsafe names that sanitize alike need disambiguation")

    def test_synthetic_final_retains_strict_v1_and_algorithm_filenames(self):
        source = Path(__file__).with_name('test_validate_manifest.py')
        spec = importlib.util.spec_from_file_location('uov_naming_fixture', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fixture = module.ManifestTests(methodName='test_valid_final')
        fixture.setUp()
        try:
            result = fixture.invoke()
            self.assertEqual(result.returncode, 0, result.stderr)
            output = fixture.case / 'reports'
            report = subprocess.run([sys.executable, str(RENDERER),
                                     str(fixture.case / 'assessment_manifest.json'),
                                     '--output-dir', str(output)], capture_output=True, text=True)
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertNotIn('DRAFT', report.stderr)
            for lang in ('zh', 'en'):
                generated = list(output.glob(f'security_assessment_report_Example-UOV-*_{lang}.md'))
                self.assertEqual(len(generated), 1, report.stdout)
                self.assertIn('Example-UOV', generated[0].read_text(encoding='utf-8'))
        finally:
            fixture.doCleanups()

    def test_existing_report_symlink_blocks_both_outputs(self):
        case = self.root / "linked-report"
        case.mkdir()
        manifest = case / "assessment_manifest.json"
        manifest.write_text(json.dumps({"assessment_state": "DRAFT",
                                        "algorithm": {"name": "UOV", "family": "UOV"}}), encoding="utf-8")
        output = case / "reports"
        output.mkdir()
        outside = self.root / "outside.md"
        outside.write_text("do not touch", encoding="utf-8")
        digest = hashlib.sha256(b"UOV").hexdigest()[:10]
        target = output / f"security_assessment_report_UOV-{digest}_en.md"
        target.symlink_to(outside)
        result = subprocess.run([sys.executable, str(RENDERER), str(manifest),
                                 "--output-dir", str(output)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)
        self.assertEqual(outside.read_text(encoding="utf-8"), "do not touch")
        self.assertEqual([p.name for p in output.iterdir()], [target.name],
                         "preflight must not write the Chinese report before detecting the English symlink")

    def test_output_directory_outside_case_is_still_rejected(self):
        case = self.root / "bounded"
        case.mkdir()
        manifest = case / "assessment_manifest.json"
        manifest.write_text(json.dumps({"assessment_state": "DRAFT",
                                        "algorithm": {"name": "UOV", "family": "UOV"}}), encoding="utf-8")
        outside = self.root / "outside"
        result = subprocess.run([sys.executable, str(RENDERER), str(manifest),
                                 "--output-dir", str(outside)],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(outside.exists())
        self.assertFalse(list(case.rglob("*.md")))


if __name__ == "__main__":
    unittest.main()
