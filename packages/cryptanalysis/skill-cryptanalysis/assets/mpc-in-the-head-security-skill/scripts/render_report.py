#!/usr/bin/env python3
"""Render synchronized Chinese/English flat-layout reports from one case manifest,
matching assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.
"""
import argparse
import json
import shlex
from pathlib import Path

from _common import case_file, read_manifest, safe_name
from validate_manifest import validate

SEVERITIES = ("Severe", "High", "Medium", "Low")
SEVERITY_ZH = {"Severe": "严重", "High": "高", "Medium": "中", "Low": "低"}
PENDING_LABEL = {"zh": "暂不评级（评测未完成）", "en": "Pending (assessment incomplete)"}
RATED_STATES = ("COMPLETE", "NOT_APPLICABLE")
ALIGN_OVERVIEW = "| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |"
ALIGN_TOOLS = "| :--- | :--- | :--- | -----: | :----- | :--- |"

TITLE = {
    "zh": "MPC-in-the-Head 密码算法安全评测报告",
    "en": "MPC-in-the-Head Cryptography Algorithm Security Assessment Report",
}
INTRO = {
    "zh": "本报告面向单个 MPC-in-the-Head 后量子签名算法，按关系与协议分流开展评测，优先评测密钥伪造、签名伪造、具体安全强度、形式化证明与代码实现安全，并为每个问题给出可执行复现代码与可审计证据；结构验证通过也不等于密码学安全认证。",
    "en": "This report assesses one MPC-in-the-Head post-quantum signature algorithm, routing the assessment by relation and protocol variant, prioritizing key forgery, signature forgery, concrete security strength, formal proof, and implementation security, with executable reproduction code and auditable evidence for every finding; passing structural validation is not cryptographic certification.",
}
STATUS = {"zh": "**{DRAFT / 待验证 | FINAL}**", "en": "**{DRAFT / PENDING VERIFICATION | FINAL}**"}
TITLES = {
    "zh": {"basic": "1. 算法基本信息", "overview": "问题总览", "tools_sum": "工具使用汇总", "conclusion": "评估结论",
           "design": "2. 算法设计安全问题及检测工具", "design_det": "设计问题详细记录",
           "proof": "3. 形式化证明问题及检测工具", "proof_det": "形式化证明问题详细记录",
           "code": "4. 算法代码安全问题及检测工具", "code_det": "代码问题详细记录"},
    "en": {"basic": "1. Algorithm Basic Information", "overview": "Finding Overview", "tools_sum": "Tool Usage Summary",
           "conclusion": "Assessment Conclusion",
           "design": "2. Algorithm Design Security Findings and Detection Tools", "design_det": "Detailed Design Finding Records",
           "proof": "3. Formal Proof Security Findings and Detection Tools", "proof_det": "Detailed Formal-Proof Finding Records",
           "code": "4. Algorithm Code Security Findings and Detection Tools", "code_det": "Detailed Code Finding Records"},
}
RISK_LABEL = {"zh": {"design": "算法设计安全", "proof": "形式化证明安全", "code": "算法代码安全", "overall": "综合风险"},
              "en": {"design": "Algorithm Design", "proof": "Formal Proof", "code": "Implementation Code",
                     "overall": "Overall Risk"}}
ISSUE_LABEL = {"zh": {"design": "设计安全", "proof": "形式化证明", "code": "代码实现"},
               "en": {"design": "Design", "proof": "Formal Proof", "code": "Implementation"}}
KIND_LABEL = {"zh": {"design": "设计分析", "proof": "形式化证明", "code": "代码分析"},
              "en": {"design": "Design Analysis", "proof": "Formal Verification", "code": "Code Analysis"}}
TOOL_KIND_OF = {"design": "EXTERNAL_ATTACK_ESTIMATOR", "proof": "FORMAL_PROOF", "code": "IMPLEMENTATION_AUDIT"}


def text(value):
    if value in (None, "", {}, []):
        return "PENDING"
    return str(value)


def flag(value, lang):
    if value in (True, False):
        return ("是" if value else "否") if lang == "zh" else ("yes" if value else "no")
    return text(value)


def cell(value):
    return text(value).replace("|", "\\|").replace("\n", "<br>")


def severity(value, lang):
    if not value or value == "PENDING":
        return PENDING_LABEL[lang]
    if value == "NOT_APPLICABLE":
        return value
    return SEVERITY_ZH.get(value, value) if lang == "zh" else value


def table(header, rows, align=None):
    out = ["| " + " | ".join(header) + " |", align or ("|" + "---|" * len(header))]
    out += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return out


def evidence_text(record):
    if isinstance(record, dict):
        if record.get("path"):
            return f"`{record.get('path')}` (sha256 `{record.get('sha256')}`)"
        return text(record.get("sha256"))
    if isinstance(record, list):
        return "; ".join(evidence_text(x) for x in record) or "PENDING"
    return text(record)


def no_findings(lang):
    return "未确认任何发现；不代表安全。" if lang == "zh" else "No confirmed findings; this does not imply security."


def highest(items):
    for value in SEVERITIES:
        if any(f.get("severity") == value for f in items):
            return value
    return ""


def findings_of(m, kind):
    findings = m.get("findings") if isinstance(m.get("findings"), dict) else {}
    items = findings.get(kind) if isinstance(findings.get(kind), list) else []
    return [f for f in items if isinstance(f, dict)]


def tools_of(m, kind=None):
    tools = m.get("tools") if isinstance(m.get("tools"), list) else []
    return [t for t in tools if isinstance(t, dict) and (kind is None or t.get("kind") == kind)]


def tool_result(t):
    if t.get("classical_bits") or t.get("quantum_bits"):
        return (f"classical {text(t.get('classical_bits'))} / quantum {text(t.get('quantum_bits'))} / "
                f"memory {text(t.get('memory_bits'))} {text(t.get('cost_unit'))}").strip()
    return t.get("obligation") or t.get("capability") or t.get("status")


def stability_text(f):
    stability = f.get("stability")
    if isinstance(stability, dict):
        return (f"kind {text(stability.get('kind'))}, runs {text(stability.get('runs'))}, "
                f"evidence {evidence_text(stability.get('evidence'))}")
    return text(stability)


def rating_of(m, key):
    ratings = m.get("ratings") if isinstance(m.get("ratings"), dict) else {}
    value = ratings.get(key)
    return value if isinstance(value, dict) else {}


def coverage_state(m, kind):
    coverage = m.get("coverage") if isinstance(m.get("coverage"), dict) else {}
    return coverage.get(kind)


def derive_tools(m):
    """Tool usage summary rows: one per tool, with the findings it covered."""
    kind_by_tool = {TOOL_KIND_OF[k]: k for k in ("design", "proof", "code")}
    rows = []
    for t in tools_of(m):
        kind = kind_by_tool.get(t.get("kind"), t.get("kind"))
        issues = [f.get("id") for f in findings_of(m, kind) if isinstance(f, dict)]
        rows.append({"name": t.get("name"), "version": t.get("version"), "kind": kind,
                     "issues": issues, "result": tool_result(t)})
    return rows


def render_header_basic(m, lang):
    """Title, intro, status marker and the chapter-1 basic information table."""
    zh = lang == "zh"
    a = m.get("algorithm") if isinstance(m.get("algorithm"), dict) else {}
    params = [p for p in a.get("parameter_sets", []) if isinstance(p, dict)]
    param_text = ", ".join(f"`{p.get('id')}` ({text(p.get('protocol'))})" for p in params) if params else "PENDING"
    fields = [
        ("算法名称", "Algorithm Name", a.get("name")),
        ("算法族", "Algorithm Family", a.get("family")),
        ("算法类别", "Algorithm Category", a.get("category")),
        ("算法版本", "Algorithm Version", a.get("version")),
        ("声称安全游戏", "Claimed Security Game", a.get("claimed_game")),
        ("是否声称形式化证明", "Proof Claimed", flag(a.get("proof_claimed"), lang)),
        ("是否提供实现", "Implementation Supplied", flag(a.get("has_implementation"), lang)),
        ("参数集（关系/协议分流）", "Parameter Sets (Relation / Protocol Routing)", param_text),
        ("评测状态", "Assessment State", m.get("assessment_state")),
    ]
    out = [f"# {TITLE[lang]}", "", f"> {INTRO[lang]}", "", STATUS[lang], "", "***", "",
           f"# {TITLES[lang]['basic']}", ""]
    out += table(["项目" if zh else "Item", "内容" if zh else "Content"],
                 [(zh_name if zh else en_name, value) for zh_name, en_name, value in fields])
    return out


def render_summary_block(m, lang):
    """Finding overview, tool usage summary and assessment conclusion — the three
    sections the templates place right after chapter 1."""
    zh = lang == "zh"
    punct = "：" if zh else ":"
    a = m.get("algorithm") if isinstance(m.get("algorithm"), dict) else {}
    notes = m.get("notes") if isinstance(m.get("notes"), dict) else {}
    all_items = [(k, f) for k in ("design", "proof", "code") for f in findings_of(m, k)]
    tool_rows = derive_tools(m)

    hdr = (["问题编号", "类别", "问题名称", "攻击目标", "检测工具", "检测结果", "严重程度", "复现入口"] if zh
           else ["Finding ID", "Category", "Finding Name", "Attack Objective", "Detection Tool",
                 "Detection Result", "Severity", "Reproduction Entry"])
    rows = []
    for kind, f in all_items:
        rep = f.get("repro") if isinstance(f.get("repro"), dict) else {}
        source = rep.get("source") if isinstance(rep.get("source"), dict) else {}
        tool_names = ", ".join(t.get("name") or "—" for t in tools_of(m, TOOL_KIND_OF[kind])) or "—"
        rows.append((f.get("id"), ISSUE_LABEL[lang][kind], f.get("name"), f.get("game"), tool_names,
                     rep.get("actual"), severity(f.get("severity"), lang),
                     source.get("path") or rep.get("scope")))
    out = ["", f"## {TITLES[lang]['overview']}", ""]
    out += table(hdr, rows or [("—", "—", "—", "—", "—", "—", "—", "—")], ALIGN_OVERVIEW)

    thdr = (["工具名称", "工具版本", "工具类别", "检测问题数量", "对应问题编号", "总体结果"] if zh
            else ["Tool Name", "Tool Version", "Tool Category", "Findings Detected",
                  "Corresponding Finding IDs", "Overall Result"])
    trows = [(t["name"], t["version"], KIND_LABEL[lang].get(t["kind"], t["kind"]), len(t["issues"]),
              ", ".join(str(i) for i in t["issues"]) or "—", t["result"]) for t in tool_rows]
    out += ["", f"## {TITLES[lang]['tools_sum']}", ""]
    out += table(thdr, trows or [("—", "—", "—", "—", "—", "—")], ALIGN_TOOLS)

    out += ["", f"## {TITLES[lang]['conclusion']}", "", f"**{text(a.get('name'))}**", ""]
    out.append(f"**{'风险等级' if zh else 'Risk Levels'}{punct}**")
    all_fs = [f for _, f in all_items]
    for kind in ("design", "proof", "code", "overall"):
        record = rating_of(m, kind)
        level = record.get("level")
        basis = record.get("basis")
        if not basis:
            count = len(all_fs if kind == "overall" else findings_of(m, kind))
            top = severity(highest(all_fs if kind == "overall" else findings_of(m, kind)), lang)
            basis = (f"覆盖状态 {text(coverage_state(m, kind) if kind != 'overall' else None)}；"
                     f"问题数量 {count}；最高问题等级 {top or '—'}" if zh else
                     f"Coverage {text(coverage_state(m, kind) if kind != 'overall' else None)}; "
                     f"findings {count}; highest severity {top or '—'}")
        line = f"- {RISK_LABEL[lang][kind]}{punct} `{severity(level, lang)}`"
        if basis:
            line += f"（{basis}）" if zh else f" ({basis})"
        out.append(line)
    main_findings = [f.get("name") for _, f in all_items[:5]]
    out += ["", f"**{'主要问题' if zh else 'Main Findings'}{punct}**", ""]
    out += [f"{i}. {text(name)}" for i, name in enumerate(main_findings, 1)] or ["1. —"]
    main_tools = [t["name"] for t in tool_rows[:5]]
    out += ["", f"**{'主要检测工具' if zh else 'Main Tools'}{punct}**", ""]
    out += [f"{i}. {text(name)}" for i, name in enumerate(main_tools, 1)] or ["1. —"]
    summary = notes.get(lang) if isinstance(notes, dict) else ""
    out += ["", f"**{'评测结论' if zh else 'Assessment Conclusion'}{punct}**", "", text(summary)]
    review = m.get("review")
    out += ["", f"**{'复核与证据边界' if zh else 'Review and Evidence Boundary'}{punct}**",
            "", f"Review: {text(review) if review else 'n/a'}."]
    return out


def render_finding(f: dict, case: Path, lang: str) -> list[str]:
    zh = lang == "zh"
    punct = "：" if zh else ":"
    labels = {
        "zh": {"name": "问题名称", "game": "安全游戏与攻击路径", "source": "来源锚点", "impact": "安全影响",
               "limitations": "复现限制", "repro": "复现代码与执行结果", "item": "项目", "content": "内容"},
        "en": {"name": "Finding Name", "game": "Security Game and Attack Path", "source": "Source Anchor",
               "impact": "Security Impact", "limitations": "Limitations",
               "repro": "Reproduction Code and Execution Result", "item": "Item", "content": "Content"},
    }[lang]
    rep = f.get("repro") if isinstance(f.get("repro"), dict) else {}
    out = [f"### {text(f.get('id'))}", ""]
    out += table([labels["item"], labels["content"]], [
        (labels["name"], f.get("name")),
        (labels["game"], f.get("game")),
        (labels["source"], f.get("source_anchor")),
        (labels["impact"], f.get("impact_" + lang)),
        (labels["limitations"], f.get("limitations_" + lang)),
    ])
    out += ["", f"**{labels['repro']}{punct}**", ""]
    source = rep.get("source") if isinstance(rep.get("source"), dict) else {}
    if source.get("path"):
        try:
            path = case_file(case, source.get("path"))
            code = path.read_text(encoding="utf-8", errors="replace")
            if len(code) > 200_000:
                code = code[:200_000] + "\n[TRUNCATED; consult verified source artifact]"
            out += [f"- source `{source.get('path')}`; sha256 `{source.get('sha256')}`",
                    "````text", code, "````"]
        except (OSError, ValueError, TypeError):
            out.append("- source: PENDING")
    else:
        out.append("- source: PENDING")
    command = rep.get("command")
    joined = shlex.join(command) if isinstance(command, list) and all(isinstance(x, str) for x in command) else "PENDING"
    out.append(f"- command: `{joined}`")
    out.append(f"- expected / actual: {text(rep.get('expected'))} / {text(rep.get('actual'))}")
    out.append(f"- stability: {stability_text(f)}")
    out.append(f"- evidence: {evidence_text(f.get('evidence'))}")
    out.append(f"- independent check: {text(f.get('independent_check'))}")
    return out


def render_section(m, case, kind, lang):
    """One findings chapter: '# N. title' + '## detailed records' only (the global
    finding-overview table replaces the per-chapter summary tables)."""
    items = findings_of(m, kind)
    out = ["", f"# {TITLES[lang][kind]}", "", f"## {TITLES[lang][kind + '_det']}", ""]
    if not items:
        out += [no_findings(lang), ""]
        return out
    for i, f in enumerate(items):
        if i:
            out += ["***", ""]
        out += render_finding(f, case, lang) + [""]
    return out


def report(m: dict, case: Path, lang: str) -> str:
    body = render_header_basic(m, lang)
    body += ["", "***", ""] + render_summary_block(m, lang)
    for kind in ("design", "proof", "code"):
        body += ["", "***", ""] + render_section(m, case, kind, lang)
    return "\n".join(body).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--output-dir", type=Path)
    ap.add_argument("--force", action="store_true", help="explicitly overwrite existing report files")
    args = ap.parse_args()
    case = args.manifest.resolve(strict=True).parent
    try:
        m = read_manifest(args.manifest)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        ap.error(str(exc))
    errors = validate(m, case, final=m.get("assessment_state") == "FINAL")
    if errors and m.get("assessment_state") != "FINAL":
        ap.error("invalid draft manifest: " + "; ".join(errors))
    out = (args.output_dir or case).resolve()
    try:
        out.relative_to(case)
    except ValueError:
        ap.error("output-dir must stay inside the case directory")
    basename = safe_name(m.get("algorithm", {}).get("name", "")) or "unidentified-mpcith"
    paths = [out / f"{basename}_security_assessment_report_{lang}.md" for lang in ("zh", "en")]
    out.mkdir(parents=True, exist_ok=True)
    for path in paths:
        if path.is_symlink():
            ap.error(f"report target must not be a symlink: {path}")
    if not args.force and any(p.exists() for p in paths):
        ap.error("report exists; use --force to explicitly replace it")
    for lang, path in zip(("zh", "en"), paths):
        path.write_text(report(m, case, lang), encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
