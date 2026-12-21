"""Contract tests for the flat, four-section UOV Markdown renderer.

Layout contract mirrors assets/report-template-{zh,en}.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.

These are synthetic manifest fixtures, not cryptanalytic evidence or certification.
"""

import importlib.util
import re
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "render_report.py"
SPEC = importlib.util.spec_from_file_location("uov_render_report_under_test", SCRIPT)
REPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT)


def finding(category, number, severity="Low"):
    identifier = f"{category}-{number:03d}"
    return {
        "category": category,
        "id": identifier,
        "title": {"zh": f"中文标题{identifier}", "en": f"English title {identifier}"},
        "description": {"zh": f"中文描述{identifier}", "en": f"English description {identifier}"},
        "severity": severity,
        "source_anchor": {"source_file": "specification.md", "locator": "section 4.2", "claim": "test claim"},
        "limitations": {"zh": "仅缩小实例", "en": "Reduced instance only"},
        "reproduction": {
            "files": [{"path": f"{identifier.lower()}.py", "language": "python",
                       "content": f"print('reproduce {identifier}')\n"}],
            "entry_file": f"{identifier.lower()}.py",
            "command": f"python3 {identifier.lower()}.py --seed 7",
            "scope": "REDUCED_INSTANCE",
            "expected": {"zh": f"中文预期{identifier}", "en": f"English expected {identifier}"},
            "actual": {"zh": f"中文实际{identifier}", "en": f"English actual {identifier}"},
            "evidence": [f"evidence/{identifier}/execution.log"],
        },
        "stability": {
            "kind": "deterministic", "confirmed": True,
            "run_records": [{"run_id": f"{identifier}-run-1", "seed": 7, "exit_code": 0,
                             "output_sha256": "a" * 64,
                             "output_log": f"evidence/{identifier}/run-1.log"}],
        },
        "cross_validation": {"independent": True, "method": f"independent checker {identifier}",
                             "evidence": [f"evidence/{identifier}/cross-check.log"]},
    }


def manifest(findings=None):
    return {
        "assessment_state": "DRAFT",
        "algorithm": {"name": "Synthetic-UOV", "family": "UOV"},
        "scope": {"design": True, "proof": True, "code": True},
        "parameter_sets": [{"id": "synthetic-set", "field_q": 256, "v": 112, "o": 44,
                            "security_strength": {"classical": {"estimate_bits": 99},
                                                  "quantum": {"estimate_bits": 48},
                                                  "external_tools": [{"name": "SyntheticSage", "version": "10.4"}]}}],
        "proof": {"claimed": True, "obligations": [{"status": "PENDING", "method": "ToyChecker"}]},
        "code": {"supplied": True, "build_kat": {"status": "PENDING", "tool": "ToyCompiler"}},
        "findings": list(findings or []),
        "ratings": {"design": "High", "proof": "Medium", "code": "Low", "overall": "High"},
        "conclusion": {"zh": "中文综合结论", "en": "English overall conclusion"},
    }


def sections(markdown):
    """Return sections keyed by numbered H1; reject duplicate numbers."""
    matches = list(re.finditer(r"(?m)^# (\d+)\s*[.．、):）]?\s+[^\n]+$", markdown))
    result = {}
    for i, match in enumerate(matches):
        number = int(match.group(1))
        if number in result:
            raise AssertionError(f"duplicate top-level section {number}")
        result[number] = markdown[match.start():matches[i + 1].start() if i + 1 < len(matches) else len(markdown)]
    return result


class RenderReportTests(unittest.TestCase):
    def render(self, data, lang="en"):
        result = REPORT.render(data, lang)
        self.assertIsInstance(result, str)
        return result

    def test_flat_four_numbered_sections_with_global_summary_and_status_marker(self):
        data = manifest([finding("DESIGN", 1), finding("PROOF", 1), finding("CODE", 1)])
        patterns = {
            "en": {2: "Detailed Design Finding Records", 3: "Detailed Formal-Proof Finding Records",
                   4: "Detailed Code Finding Records"},
            "zh": {2: "设计问题详细记录", 3: "形式化证明问题详细记录", 4: "代码问题详细记录"},
        }
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                parts = sections(output)
                self.assertEqual(list(parts), [1, 2, 3, 4], output)
                self.assertIn("Synthetic-UOV", parts[1])
                self.assertIn("synthetic-set", parts[1])
                # exactly nine basic-information rows, no 1.x subsections; the
                # three global summary tables share the chapter-1 span, so cut
                # the basic table off at the overview heading first
                self.assertNotRegex(output, r"(?m)^#{1,6} 1\.\d")
                basic_part = parts[1].split("## Finding Overview" if lang == "en" else "## 问题总览")[0]
                basic_rows = [line for line in basic_part.splitlines() if line.startswith("|")]
                self.assertEqual(len(basic_rows), 11, basic_rows)  # header + separator + 9 rows
                # fixed status marker, never a dynamic certification statement
                marker = "**{DRAFT / PENDING VERIFICATION | FINAL}**" if lang == "en" else "**{DRAFT / 待验证 | FINAL}**"
                self.assertIn(marker, output)
                self.assertNotRegex(output, r"(?m)^# [56]\.")
                # the three global summary blocks sit between chapter 1 and chapter 2
                summary = output.split("# 2.")[0]
                for block in (("Finding Overview", "Tool Usage Summary", "Assessment Conclusion") if lang == "en"
                              else ("问题总览", "工具使用汇总", "评估结论")):
                    self.assertRegex(summary, r"(?m)^## " + re.escape(block) + r"\s*$")
                for index, detail in patterns[lang].items():
                    self.assertRegex(parts[index], r"(?m)^## " + re.escape(detail) + r"\s*$")
                for index, category in ((2, "DESIGN"), (3, "PROOF"), (4, "CODE")):
                    self.assertRegex(parts[index], rf"(?m)^### (?!#)[^\n]*{category}-001\b")

    def test_shuffled_input_groups_findings_and_preserves_order_within_category(self):
        data = manifest([finding("CODE", 1), finding("DESIGN", 1),
                         finding("PROOF", 1), finding("DESIGN", 2)])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                parts = sections(self.render(data, lang))
                self.assertLess(parts[2].index("DESIGN-001"), parts[2].index("DESIGN-002"))
                for section, ids, excluded in ((2, ("DESIGN-001", "DESIGN-002"), ("PROOF-001", "CODE-001")),
                                               (3, ("PROOF-001",), ("DESIGN-001", "CODE-001")),
                                               (4, ("CODE-001",), ("DESIGN-001", "PROOF-001"))):
                    for identifier in ids:
                        self.assertIn(identifier, parts[section])
                    for identifier in excluded:
                        self.assertNotIn(identifier, parts[section])

    def test_finding_overview_lists_every_finding_once(self):
        data = manifest([finding("DESIGN", 1), finding("DESIGN", 2), finding("CODE", 1),
                         finding("PROOF", 1)])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                overview = output.split("## Tool Usage Summary" if lang == "en" else "## 工具使用汇总")[0]
                overview = overview.split("## Finding Overview" if lang == "en" else "## 问题总览")[1]
                for identifier in ("DESIGN-001", "DESIGN-002", "PROOF-001", "CODE-001"):
                    rows = [row for row in overview.splitlines()
                            if row.startswith("|") and identifier in row]
                    self.assertEqual(len(rows), 1, (identifier, rows))

    def test_tool_usage_summary_covers_case_level_executions(self):
        data = manifest([])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                summary = output.split("## Assessment Conclusion" if lang == "en" else "## 评估结论")[0]
                summary = summary.split("## Tool Usage Summary" if lang == "en" else "## 工具使用汇总")[1]
                for tool in ("SyntheticSage", "ToyChecker", "ToyCompiler"):
                    self.assertIn(tool, summary)
                for capability in ("CAPABILITY:security_strength", "CAPABILITY:proof_obligation",
                                   "CAPABILITY:build_kat"):
                    self.assertIn(capability, summary)
                self.assertRegex(summary, r"\| :--- \| :--- \| :--- \| -----: \|")

    def test_assessment_conclusion_reports_all_dimensions_and_severities(self):
        data = manifest([finding("DESIGN", 1, "Severe"), finding("DESIGN", 2, "High"),
                         finding("PROOF", 1, "Medium"), finding("CODE", 1, "Low")])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                conclusion = self.render(data, lang).split("# 2.")[0]
                conclusion = conclusion.split("## Assessment Conclusion" if lang == "en" else "## 评估结论")[1]
                for dimension in (("Algorithm Design", "Formal Proof", "Implementation Code", "Overall Risk")
                                  if lang == "en" else
                                  ("算法设计安全", "形式化证明安全", "算法代码安全", "综合风险")):
                    self.assertIn(dimension, conclusion)
                for severity in (("Severe", "High", "Medium", "Low") if lang == "en"
                                 else ("严重", "高", "中", "低")):
                    self.assertIn(severity, conclusion)
                self.assertIn("English overall conclusion" if lang == "en" else "中文综合结论", conclusion)

    def test_bilingual_fields_do_not_leak_opposite_language(self):
        data = manifest([finding("DESIGN", 1), finding("PROOF", 1), finding("CODE", 1)])
        for lang, expected, actual, conclusion, absent in (
                ("en", "English expected DESIGN-001", "English actual DESIGN-001",
                 "English overall conclusion", "中文"),
                ("zh", "中文预期DESIGN-001", "中文实际DESIGN-001", "中文综合结论", "English")):
            with self.subTest(lang=lang):
                result = self.render(data, lang)
                self.assertIn(expected, result)
                self.assertIn(actual, result)
                self.assertIn(conclusion, result)
                self.assertNotIn(absent, result)

    def test_finding_contains_reproduction_evidence_stability_and_cross_validation(self):
        data = manifest([finding("DESIGN", 1, "Severe")])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                details = sections(self.render(data, lang))[2]
                for fragment in ("DESIGN-001", "specification.md", "section 4.2",
                                 "REDUCED_INSTANCE", "design-001.py", "python3 design-001.py --seed 7",
                                 "print('reproduce DESIGN-001')", "evidence/DESIGN-001/execution.log",
                                 "deterministic", "DESIGN-001-run-1", "evidence/DESIGN-001/run-1.log",
                                 "a" * 64, "independent checker DESIGN-001"):
                    self.assertIn(fragment, details)
                self.assertIn("English expected DESIGN-001" if lang == "en" else "中文预期DESIGN-001", details)
                self.assertIn("English actual DESIGN-001" if lang == "en" else "中文实际DESIGN-001", details)
                self.assertIn("Reduced instance only" if lang == "en" else "仅缩小实例", details)
                self.assertRegex(details, r"(?m)^```+python\s*$")
                self.assertNotRegex(details, r"(?m)^---\s*$")

    def test_empty_categories_state_coverage_without_finding_ids(self):
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                parts = sections(self.render(manifest([]), lang))
                for index in (2, 3, 4):
                    self.assertNotRegex(parts[index], r"(?m)^### (?!#).*-(?:\d{3})\b")
                    self.assertRegex(parts[index], r"No finding recorded|absence of findings"
                                     if lang == "en" else r"评测未完成|未登记发现")

    def test_partial_scope_and_missing_fields_do_not_fabricate_security_or_evidence(self):
        data = {"assessment_state": "DRAFT", "algorithm": {"name": "Sparse-UOV"},
                "scope": {"design": True, "proof": False, "code": False},
                "findings": [{"category": "DESIGN", "id": "DESIGN-009",
                              "title": {"en": "Sparse item", "zh": "稀疏发现"},
                              "description": {"en": "Not investigated", "zh": "尚未调查"}}],
                "ratings": {"design": "PENDING", "proof": "NOT_APPLICABLE",
                            "code": "NOT_APPLICABLE", "overall": "PENDING"}}
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                parts = sections(output)
                self.assertEqual(list(parts), [1, 2, 3, 4])
                self.assertIn("DESIGN-009", parts[2])
                for index in (3, 4):
                    self.assertIn("outside assessment scope" if lang == "en" else "不在评估范围内", parts[index])
                self.assertNotIn("FULL_PARAMETERS", output)
                self.assertNotIn("REDUCED_INSTANCE", output)
                self.assertNotIn("sha256=" + "0" * 64, output)
                self.assertNotRegex(output.lower(), r"(?:proven secure|certified secure|已认证安全)")

    def test_table_cells_escape_pipe_in_user_controlled_finding_text(self):
        item = finding("DESIGN", 1)
        item["title"] = {"zh": "油|醋边界", "en": "oil|vinegar boundary"}
        data = manifest([item])
        for lang, token in (("en", "oil"), ("zh", "油")):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                overview = output.split("## Tool Usage Summary" if lang == "en" else "## 工具使用汇总")[0]
                overview = overview.split("## Finding Overview" if lang == "en" else "## 问题总览")[1]
                rows = [line for line in overview.splitlines() if line.startswith("|") and token in line]
                self.assertTrue(rows, "finding title should be visible in the overview table")
                self.assertTrue(any(r"\|" in row for row in rows), rows)
                self.assertFalse(any(re.search(r"(?<!\\)\|vinegar", row) for row in rows))
                # the detail record must still show the (quoted) raw title
                self.assertIn("oil|vinegar boundary" if lang == "en" else "油|醋边界",
                              sections(output)[2])


if __name__ == "__main__":
    unittest.main()
