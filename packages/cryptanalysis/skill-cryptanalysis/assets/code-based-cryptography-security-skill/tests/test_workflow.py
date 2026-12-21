import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1]


class DraftWorkflowTest(unittest.TestCase):
    def test_draft_covers_pdf_criteria_and_cannot_be_final(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "submission.bin"
            source.write_bytes(b"test fixture")
            case = root / "case"
            subprocess.run([sys.executable, str(SKILL / "scripts/init_assessment.py"), str(case), "--source", str(source), "--category", "KEM", "--project-root", str(root)], check=True, capture_output=True)
            manifest = case / "assessment_manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(data["query_bound"]["maximum_queries"], "2^80")
            self.assertEqual(len(data["criteria"]), 6)
            self.assertEqual(data["algorithm"]["math_basis"], "Code-based")
            draft = subprocess.run([sys.executable, str(SKILL / "scripts/validate_manifest.py"), str(manifest)], capture_output=True, text=True)
            self.assertEqual(draft.returncode, 0, draft.stderr)
            final = subprocess.run([sys.executable, str(SKILL / "scripts/validate_manifest.py"), str(manifest), "--final"], capture_output=True, text=True)
            self.assertNotEqual(final.returncode, 0)
            self.assertIn("criteria.concrete_security", final.stderr)
            subprocess.run([sys.executable, str(SKILL / "scripts/render_report.py"), str(manifest), "--output-dir", str(case)], check=True, capture_output=True)
            zh = (case / "security_assessment_report_zh.md").read_text(encoding="utf-8")
            en = (case / "security_assessment_report_en.md").read_text(encoding="utf-8")
            self.assertIn("DRAFT", zh)
            self.assertIn("待验证", zh)
            self.assertIn("# 4. 算法代码安全问题及检测工具", zh)
            self.assertIn("{DRAFT / PENDING VERIFICATION | FINAL}", en)
            self.assertIn("# 4. Algorithm Code Security Findings and Detection Tools", en)


if __name__ == "__main__":
    unittest.main()
