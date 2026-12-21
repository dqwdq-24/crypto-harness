"""Contract tests for the bilingual, flat-layout multivariate Markdown renderer.

Layout standard: the flat template shared with the lattice skill — fixed
header/status marker, one 9-row basic-information table, then the global
finding overview / tool usage summary / assessment conclusion, then chapters
2-4 holding only the detailed per-finding records separated by '***'.

These are synthetic manifest fixtures, not cryptanalytic evidence or certification.
"""

import importlib.util
import re
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "render_report.py"
SPEC = importlib.util.spec_from_file_location("multivariate_render_report_under_test", SCRIPT)
REPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT)

STATUS = {"zh": "**{DRAFT / 待验证 | FINAL}**", "en": "**{DRAFT / PENDING VERIFICATION | FINAL}**"}
ALIGN_OVERVIEW = "| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |"
ALIGN_TOOLS = "| :--- | :--- | :--- | -----: | :----- | :--- |"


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
                                                  "attacks": [{"name": "MINRANK_KEY_RECOVERY",
                                                               "applicable": True,
                                                               "source_anchor": {"source_file": "spec.md",
                                                                                 "locator": "s9"}},
                                                              {"name": "RECONCILIATION",
                                                               "applicable": False,
                                                               "exclusion_evidence": ["evidence/recon.log"]}],
                                                  "external_tools": [{"name": "SyntheticSage", "version": "10.4"}],
                                                  },
                           "priority_tracks": [{"track": "KEY_FORGERY", "status": "COMPLETE",
                                                "game": {"type": "TARGET_KEY_EUF-CMA"},
                                                "campaigns": [{"kind": "forgery", "run_records": [{"run_id": "r1"}]}]}],
                           "data_sources": [{"source_file": "specification.md", "locator": "table 3"}]}],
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

    def subsection(self, output, lang, index):
        """Text of the index-th '## ' subsection inside section 1."""
        head = {1: ("## Finding Overview", "## 问题总览"),
                2: ("## Tool Usage Summary", "## 工具使用汇总"),
                3: ("## Assessment Conclusion", "## 评估结论")}[index][0 if output.lstrip().startswith("# Multivariate") else 1]
        rest = output.split(head, 1)[1]
        return rest.split("\n## ", 1)[0] if "\n## " in rest else rest

    def test_flat_top_level_sections_and_required_subsections_in_both_languages(self):
        data = manifest([finding("DESIGN", 1), finding("PROOF", 1), finding("CODE", 1)])
        patterns = {
            "zh": {1: ("问题总览", "工具使用汇总", "评估结论"),
                   2: ("设计问题详细记录",), 3: ("形式化证明问题详细记录",), 4: ("代码问题详细记录",)},
            "en": {1: ("finding overview", "tool usage summary", "assessment conclusion"),
                   2: ("detailed design finding records",), 3: ("detailed formal-proof finding records",),
                   4: ("detailed code finding records",)},
        }
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                parts = sections(output)
                self.assertEqual(list(parts), [1, 2, 3, 4], output)
                self.assertIn("Synthetic-UOV", parts[1])
                self.assertIn("synthetic-set", parts[1])
                self.assertIn(STATUS[lang], output)
                for index, concepts in patterns[lang].items():
                    subheadings = "\n".join(re.findall(r"(?m)^## (?!#)[^\n]+", parts[index])).lower()
                    for concept in concepts:
                        self.assertIn(concept, subheadings, (lang, index, subheadings))
                for index, category in ((2, "DESIGN"), (3, "PROOF"), (4, "CODE")):
                    self.assertRegex(parts[index], rf"(?m)^### (?!#)[^\n]*{category}-001\b")
                self.assertNotRegex(output, r"(?m)^---\s*$")

    def test_basic_information_table_has_exactly_nine_rows(self):
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(manifest([]), lang)
                block = output[output.index("# 1."):]
                block = block.split("***", 1)[0]
                rows = [line for line in block.splitlines() if line.startswith("|")]
                self.assertEqual(len(rows), 11, rows)  # header + separator + 9 data rows

    def test_global_overview_table_uses_flat_alignment_and_lists_every_finding(self):
        data = manifest([finding("DESIGN", 1), finding("CODE", 1)])
        for lang, manual in (("en", "Manual analysis"), ("zh", "人工分析")):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                self.assertIn(ALIGN_OVERVIEW, output)
                self.assertIn(ALIGN_TOOLS, output)
                overview = self.subsection(output, lang, 1)
                for identifier in ("DESIGN-001", "CODE-001"):
                    self.assertIn(identifier, overview)
                self.assertIn("design-001.py", overview)  # reproduction-entry column
                self.assertIn(manual, overview)           # findings without tools
                self.assertNotIn("PROOF-001", overview)

    def test_tool_usage_summary_aggregates_finding_and_case_tools(self):
        item = finding("DESIGN", 1)
        item["tools"] = [{"name": {"zh": "多变量求解器", "en": "MQSolver"}, "version": "1.2",
                          "type": {"zh": "静态分析", "en": "static"}, "target": "public map",
                          "command": "python3 mq.py", "result": {"zh": "未破", "en": "no break"},
                          "evidence_files": ["evidence/DESIGN-001/mq.log"]}]
        data = manifest([item])
        for lang, solver in (("en", "MQSolver"), ("zh", "多变量求解器")):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                summary = self.subsection(output, lang, 2)
                for tool in ("SyntheticSage", "ToyChecker", "ToyCompiler"):
                    self.assertIn(tool, summary)
                self.assertIn(solver, summary)
                self.assertIn("DESIGN-001", summary)
                for reference in ("STRENGTH:synthetic-set", "OBLIGATION:1", "CAPABILITY:build_kat"):
                    self.assertIn(reference, summary)
                self.assertIn("10.4", summary)
                self.assertIn("1.2", summary)

    def test_parameter_profile_and_scope_survive_in_basic_information(self):
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                basic = self.render(manifest([]), lang)
                basic = basic[basic.index("# 1."):]
                basic = basic.split("***", 1)[0]
                for fragment in ("synthetic-set", "256", "112", "44",
                                 "MINRANK_KEY_RECOVERY", "RECONCILIATION", "evidence/recon.log",
                                 "99bit", "48bit", "TARGET_KEY_EUF-CMA", "forgery:1",
                                 "specification.md", "table 3"):
                    self.assertIn(fragment, basic, fragment)

    def test_assessment_conclusion_lists_four_risk_levels_with_counts_and_tools(self):
        data = manifest([finding("DESIGN", 1, "Severe"), finding("DESIGN", 2, "High"),
                         finding("PROOF", 1, "Medium"), finding("CODE", 1, "Low")])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                conclusion = self.subsection(self.render(data, lang), lang, 3)
                for dimension in (("算法设计安全", "形式化证明安全", "算法代码实现安全", "综合风险") if lang == "zh" else
                                  ("Algorithm Design", "Formal Proof", "Implementation Code", "Overall Risk")):
                    self.assertIn(dimension, conclusion)
                for level in (("严重", "高", "中", "低") if lang == "zh" else ("Severe", "High", "Medium", "Low")):
                    self.assertIn(level, conclusion)
                for level in (("高", "中", "低") if lang == "zh" else ("High", "Medium", "Low")):
                    self.assertIn(f"`{level}`", conclusion)
                self.assertIn("SyntheticSage", conclusion)  # main-tools fallback from derived tools

    def test_status_marker_is_fixed_template_placeholder_regardless_of_state(self):
        data = manifest([])
        data["assessment_state"] = "FINAL"
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                output = self.render(data, lang)
                self.assertIn(STATUS[lang], output)
                self.assertNotIn("草稿", output)
                self.assertNotIn("DRAFT / no security claim", output)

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

    def test_findings_within_a_chapter_are_separated_by_star_rules_only(self):
        data = manifest([finding("DESIGN", 1), finding("DESIGN", 2)])
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                chapter = sections(self.render(data, lang))[2]
                self.assertRegex(chapter, r"(?m)^\*\*\*\s*$")
                self.assertNotRegex(chapter, r"(?m)^---\s*$")

    def test_empty_chapters_state_incompleteness_or_out_of_scope(self):
        data = manifest([])
        data["scope"] = {"design": True, "proof": False, "code": False}
        for lang, incomplete, na in (("en", "Assessment is incomplete", "Not applicable"),
                                     ("zh", "评测未完成", "不适用")):
            with self.subTest(lang=lang):
                parts = sections(self.render(data, lang))
                self.assertIn(incomplete, parts[2])
                self.assertIn(na, parts[3])
                self.assertIn(na, parts[4])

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

    def test_table_cells_escape_pipe_in_user_controlled_finding_text(self):
        item = finding("DESIGN", 1)
        item["title"] = {"zh": "油|醋边界", "en": "oil|vinegar boundary"}
        data = manifest([item])
        for lang, token in (("en", "oil"), ("zh", "油")):
            with self.subTest(lang=lang):
                overview = self.subsection(self.render(data, lang), lang, 1)
                rows = [line for line in overview.splitlines() if line.startswith("|") and token in line]
                self.assertTrue(rows, "finding title should be visible in the overview table")
                self.assertTrue(any(r"\|" in row for row in rows), rows)
                self.assertFalse(any(re.search(r"(?<!\\)\|vinegar", row) for row in rows))


if __name__ == "__main__":
    unittest.main()
