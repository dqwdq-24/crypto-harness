#!/usr/bin/env python3
"""Render hash-based signature assessment manifests into the flat report layout
shared by assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.

The status line is the fixed template placeholder; this script never calls
validate_manifest (run scripts/validate_manifest.py separately before use).
Domain derivations kept from the previous layout: finding-ID prefix routing
(DESIGN-*/PROOF-*/CODE-*), tool aggregation from tool_execution runs,
severity ordering, per-finding stability run_records tables and independent
cross-validation tables.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

SEVERITIES_DESC = ["Severe", "High", "Medium", "Low"]
SEV_RANK = {s: i for i, s in enumerate(SEVERITIES_DESC)}
SEVERITY_ZH = {"Severe": "严重", "High": "高", "Medium": "中", "Low": "低",
               "PENDING": "暂不评级（评测未完成）", "NOT_APPLICABLE": "不适用"}
SEVERITY_EN = {"NOT_APPLICABLE": "Not applicable"}
ALIGN_OVERVIEW = "| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |"
ALIGN_TOOLS = "| :--- | :--- | :--- | -----: | :----- | :--- |"

PREFIXES = {"design": "DESIGN-", "proof": "PROOF-", "code": "CODE-"}
TRACKS = ("KEY_FORGERY", "SIGNATURE_FORGERY", "SECURITY_STRENGTH")
TRACK_LABELS = {
    "KEY_FORGERY": ("密钥伪造", "Key Forgery"),
    "SIGNATURE_FORGERY": ("签名伪造（EUF-CMA/状态重用）", "Signature Forgery (EUF-CMA/state reuse)"),
    "SECURITY_STRENGTH": ("具体安全强度", "Concrete Security Strength"),
}
CAP_KIND = {"external_hash_security_analysis": "design", "formal_computational": "proof",
            "static_analysis": "code", "sanitizer": "code", "dynamic_analysis": "code",
            "fuzzing": "code"}
CAP_ZH = {"external_hash_security_analysis": "外部杂凑安全分析", "formal_computational": "形式化计算验证",
          "static_analysis": "静态分析", "sanitizer": "消毒器检测", "dynamic_analysis": "动态分析",
          "fuzzing": "模糊测试"}
CAP_EN = {"external_hash_security_analysis": "External hash security analysis",
          "formal_computational": "Formal computational verification",
          "static_analysis": "Static analysis", "sanitizer": "Sanitizer",
          "dynamic_analysis": "Dynamic analysis", "fuzzing": "Fuzzing"}

TXT = {
    "zh": {
        "title_suffix": " 安全评估报告",
        "title_fallback": "杂凑基后量子密码安全评估报告",
        "intro": "本报告面向单个明确版本的杂凑基后量子签名算法（如 XMSS、LMS/HSS、SPHINCS+/SLH-DSA），优先评测密钥伪造、签名伪造（EUF-CMA/状态重用）、具体安全强度、形式化证明和代码安全，并对有状态签名的状态管理风险单独核查。每个最终问题必须包含可执行复现代码、循环稳定性验证和可审计证据。",
        "status": "**{DRAFT / 待验证 | FINAL}**",
        "basic": "1. 算法基本信息",
        "overview": "问题总览",
        "tools_sum": "工具使用汇总",
        "conclusion": "评估结论",
        "design": "2. 算法设计安全问题及检测工具", "design_det": "设计问题详细记录",
        "proof": "3. 形式化证明问题及检测工具", "proof_det": "形式化证明问题详细记录",
        "code": "4. 算法代码安全问题及检测工具", "code_det": "代码问题详细记录",
        "lbl_risk": "风险等级", "lbl_main_findings": "主要问题", "lbl_main_tools": "主要检测工具",
        "lbl_summary": "评测结论", "lbl_tracks": "优先评测路径",
        "pending": "暂不评级（评测未完成）", "manual": "人工分析/未运行工具",
        "no_findings": "本维度未记录问题；未发现问题不等于安全性已得到证明。",
        "lbl_name": "问题名称", "lbl_objective": "攻击目标", "lbl_description": "问题描述",
        "lbl_anchors": "来源锚点", "lbl_tools": "检测工具", "lbl_result": "检测结论",
        "lbl_impact": "安全影响", "lbl_severity": "严重程度", "lbl_fix": "修复建议",
        "repro": "复现代码与执行结果", "scope": "复现范围", "entry": "入口文件", "workdir": "工作目录",
        "evidence": "证据文件", "command": "运行命令", "expected": "预期结果", "actual": "实际结果",
        "limitations": "复现限制", "repro_file": "复现文件",
        "stability": "稳定性与循环复核", "st_status": "稳定性状态", "st_kind": "验证类别",
        "st_completed": "完成次数", "st_passed": "通过次数", "st_summary": "稳定性结论",
        "run_hdr": ["Run", "Seed", "退出码", "结果", "耗时(s)", "环境", "输出日志", "输出 SHA-256"],
        "cv": "独立交叉验证", "cv_hdr": ["状态", "验证方法", "与主验证独立", "验证结果", "证据"],
        "cap_labels": CAP_ZH,
        "km": {"design": "设计分析", "proof": "形式化证明", "code": "代码分析"},
        "dim": {"design": "算法设计安全", "proof": "形式化证明安全", "code": "算法代码安全", "overall": "综合风险"},
        "cat": {"design": "设计安全", "proof": "形式化证明", "code": "代码实现"},
        "ohdr": ["问题编号", "类别", "问题名称", "攻击目标", "检测工具", "检测结果", "严重程度", "复现入口"],
        "thdr": ["工具名称", "工具版本", "工具类别", "检测问题数量", "对应问题编号", "总体结果"],
        "fields": ["算法编号", "算法名称", "算法类别", "数学基础（H= 抗碰撞杂凑）",
                   "杂凑基结构族（Merkle 树 / OTS）", "算法版本", "参数集", "Commit ID", "评测日期"],
        "basis_none": "无问题记录",
        "basis_fmt": "共 {n} 个问题（严重 {a}、高 {b}、中 {c}、低 {d}）",
        "evidence_lbl": "证据",
    },
    "en": {
        "title_suffix": " Security Assessment Report",
        "title_fallback": "Hash-Based Post-Quantum Security Assessment Report",
        "intro": "This report assesses one versioned hash-based post-quantum signature (e.g. XMSS, LMS/HSS, SPHINCS+/SLH-DSA), prioritizing key forgery, signature forgery (EUF-CMA/state reuse), concrete security strength, formal proof, and code security, with explicit review of state-management risk for stateful schemes. Every final finding must include executable reproduction code, repeated stability validation, and auditable evidence.",
        "status": "**{DRAFT / PENDING VERIFICATION | FINAL}**",
        "basic": "1. Algorithm Basic Information",
        "overview": "Finding Overview",
        "tools_sum": "Tool Usage Summary",
        "conclusion": "Assessment Conclusion",
        "design": "2. Algorithm Design Security Findings and Detection Tools", "design_det": "Detailed Design Finding Records",
        "proof": "3. Formal Proof Security Findings and Detection Tools", "proof_det": "Detailed Formal-Proof Finding Records",
        "code": "4. Algorithm Code Security Findings and Detection Tools", "code_det": "Detailed Code Finding Records",
        "lbl_risk": "Risk Levels", "lbl_main_findings": "Main Findings", "lbl_main_tools": "Main Tools",
        "lbl_summary": "Assessment Conclusion", "lbl_tracks": "Priority Tracks",
        "pending": "Pending (assessment incomplete)", "manual": "Manual analysis / tool not executed",
        "no_findings": "No findings recorded for this dimension; absence of findings is not proof of security.",
        "lbl_name": "Finding Name", "lbl_objective": "Attack Objective", "lbl_description": "Description",
        "lbl_anchors": "Source Anchors", "lbl_tools": "Tools", "lbl_result": "Detection Conclusion",
        "lbl_impact": "Security Impact", "lbl_severity": "Severity", "lbl_fix": "Remediation",
        "repro": "Reproduction Code and Execution Result", "scope": "Reproduction Scope", "entry": "Entry File",
        "workdir": "Working Directory", "evidence": "Evidence Files", "command": "Command",
        "expected": "Expected Result", "actual": "Actual Result", "limitations": "Limitations",
        "repro_file": "Reproduction File",
        "stability": "Stability and Repeated Validation", "st_status": "Stability Status", "st_kind": "Validation Kind",
        "st_completed": "Completed Runs", "st_passed": "Passed Runs", "st_summary": "Stability Conclusion",
        "run_hdr": ["Run", "Seed", "Exit Code", "Outcome", "Duration(s)", "Environment", "Output Log", "Output SHA-256"],
        "cv": "Independent Cross-Validation", "cv_hdr": ["Status", "Method", "Independent from Primary", "Result", "Evidence"],
        "cap_labels": CAP_EN,
        "km": {"design": "Design Analysis", "proof": "Formal Verification", "code": "Code Analysis"},
        "dim": {"design": "Algorithm Design", "proof": "Formal Proof", "code": "Implementation Code", "overall": "Overall Risk"},
        "cat": {"design": "Design", "proof": "Formal Proof", "code": "Implementation"},
        "ohdr": ["Finding ID", "Category", "Finding Name", "Attack Objective", "Detection Tool", "Detection Result", "Severity", "Reproduction Entry"],
        "thdr": ["Tool Name", "Tool Version", "Tool Category", "Findings Detected", "Corresponding Finding IDs", "Overall Result"],
        "fields": ["Algorithm ID", "Algorithm Name", "Algorithm Category", "Mathematical Basis (H= collision-resistant hash)",
                   "Hash-Based Construction Family (Merkle tree / OTS)", "Algorithm Version", "Parameter Sets", "Commit ID", "Assessment Date"],
        "basis_none": "No findings recorded",
        "basis_fmt": "{n} findings (Severe {a}, High {b}, Medium {c}, Low {d})",
        "evidence_lbl": "Evidence",
    },
}


def loc(v, lang):
    if v is None:
        return ""
    if isinstance(v, dict):
        if lang in v:
            return str(v.get(lang) or "")
        if "en" in v:
            return str(v.get("en") or "")
        if "zh" in v:
            return str(v.get("zh") or "")
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    if isinstance(v, list):
        return ", ".join(loc(x, lang) for x in v)
    return str(v)


def cell(v, lang):
    return loc(v, lang).replace("|", "\\|").replace("\n", "<br>")


def quote(v, lang):
    s = loc(v, lang).strip() or "—"
    return "\n".join("> " + line if line else ">" for line in s.splitlines())


def code_block(content, language=""):
    content = str(content or "")
    fence = "````" if "```" in content else "```"
    return [f"{fence}{language}", content.rstrip(), fence]


def severity(v, lang):
    if not v:
        return ""
    if v == "PENDING":
        return TXT[lang]["pending"]
    return SEVERITY_ZH.get(v, v) if lang == "zh" else SEVERITY_EN.get(v, v)


def item_content(lang):
    return ("Item", "Content") if lang == "en" else ("项目", "内容")


def findings_of(data, kind):
    prefix = PREFIXES[kind]
    return [f for f in data.get("findings", []) if isinstance(f, dict) and str(f.get("id", "")).startswith(prefix)]


def finding_runs(data, kind):
    """tool_execution runs associated with a finding kind (domain routing:
    external hash analysis -> design, formal -> proof, code tools -> code)."""
    runs = []
    for run in data.get("tool_execution", []) or []:
        if isinstance(run, dict) and CAP_KIND.get(str(run.get("capability", "")), "design") == kind:
            runs.append(run)
    return runs


def tools_text(data, kind, lang):
    vals = [loc(r.get("tool_name"), lang) or str(r.get("capability", ""))
            for r in finding_runs(data, kind) if r.get("tool_name") or r.get("capability")]
    return ", ".join(vals) or TXT[lang]["manual"]


def objective_label(v, lang):
    if v in TRACK_LABELS:
        return TRACK_LABELS[v][1 if lang == "en" else 0]
    return loc(v, lang) or "—"


def derive_tools(data):
    """Aggregate tool_execution runs by (tool, version); associate each run with
    the finding IDs of its capability kind so 检测问题数量/对应问题编号 stay filled."""
    agg = {}
    for run in data.get("tool_execution", []) or []:
        if not isinstance(run, dict):
            continue
        cap = str(run.get("capability", "") or "")
        kind = CAP_KIND.get(cap, "design")
        name = loc(run.get("tool_name"), "en") or cap or kind
        version = str(run.get("version", "") or "")
        key = (name, version)
        rec = agg.setdefault(key, {"name": run.get("tool_name") or cap or kind,
                                   "version": run.get("version"), "kinds": set(),
                                   "issues": set(), "results": [], "evidence": []})
        rec["kinds"].add(kind)
        rec["issues"].update(str(f.get("id", "")) for f in findings_of(data, kind))
        line = "{}: {}".format(TXT["en"]["cap_labels"].get(cap, cap) or cap or kind,
                               run.get("status", "PENDING"))
        if run.get("exit_code") is not None:
            line += " (exit {})".format(run.get("exit_code"))
        rec["results"].append(line)
        for item in (run.get("evidence_files") or []):
            item = str(item)
            if item not in rec["evidence"]:
                rec["evidence"].append(item)
    out = []
    for rec in agg.values():
        rec["kinds"] = sorted(rec["kinds"])
        rec["issues"] = sorted(rec["issues"])
        out.append(rec)
    return out


def render_header_basic(data, lang):
    """Family title, intro, fixed status marker and the 9-row chapter-1 table.

    The verified assessed name remains in section 1 and the output filenames;
    keeping the H1 stable makes all family renderers share one report shape.
    """
    t = TXT[lang]
    a = data.get("algorithm", {}) or {}
    name = loc(a.get("name"), lang)
    title = t["title_fallback"]
    param_sets = [p.get("name") for p in data.get("parameter_sets", []) if isinstance(p, dict) and p.get("name")]
    vals = [a.get("id"), a.get("name"), a.get("category"), a.get("math_basis"), a.get("family"),
            a.get("version"), param_sets or "PENDING", a.get("commit"), data.get("assessment_date")]
    item, content = item_content(lang)
    out = [f"# {title}", "", f"> {t['intro']}", "", t["status"], "", "***", "",
           f"# {t['basic']}", "",
           f"| {item} | {content} |", "|---|---|"]
    out += [f"| {k} | {cell(v, lang)} |" for k, v in zip(t["fields"], vals)]
    return out


def render_tools_table(runs, lang):
    t = TXT[lang]
    item, content = item_content(lang)
    labels = {
        "zh": {"name": "工具名称", "version": "工具版本", "capability": "能力", "status": "状态",
               "exit_code": "退出码", "command": "执行命令", "evidence": "证据文件"},
        "en": {"name": "Tool", "version": "Version", "capability": "Capability", "status": "Status",
               "exit_code": "Exit Code", "command": "Command", "evidence": "Evidence Files"},
    }[lang]
    out = [f"| {item} | {content} |", "|---|---|"]
    ts = runs or [{}]
    for i, run in enumerate(ts, 1):
        prefix = "" if i == 1 else (("工具 {} - " if lang == "zh" else "Tool {} - ").format(i))
        cap = str(run.get("capability", "") or "")
        cap_label = t["cap_labels"].get(cap, cap)
        rows = [(labels["name"], run.get("tool_name") or cap_label or t["manual"]),
                (labels["version"], run.get("version")),
                (labels["capability"], cap_label),
                (labels["status"], run.get("status")),
                (labels["exit_code"], run.get("exit_code")),
                (labels["command"], run.get("command")),
                (labels["evidence"], run.get("evidence_files"))]
        for k, v in rows:
            if v is not None and v != "":
                out.append(f"| {prefix}{k} | {cell(v, lang)} |")
    return out


def render_reproduction(f, lang):
    t = TXT[lang]
    r = f.get("reproduction") or {}
    if not r:
        return []
    punct = "：" if lang == "zh" else ":"
    item, content = item_content(lang)
    out = [f"**{t['repro']}{punct}**", "", f"| {item} | {content} |", "|---|---|",
           f"| {t['scope']} | {cell(r.get('scope'), lang)} |",
           f"| {t['entry']} | {cell(r.get('entry_file'), lang)} |",
           f"| {t['workdir']} | {cell(r.get('working_directory'), lang)} |",
           f"| {t['evidence']} | {cell(r.get('evidence_files', []), lang)} |"]
    for source in r.get("files", []) or []:
        if not isinstance(source, dict):
            continue
        out += ["", f"**{t['repro_file']}{punct} `{source.get('path', '')}`**", ""]
        out += code_block(source.get("content", ""), source.get("language", "text"))
    out += ["", f"**{t['command']}{punct}**", ""] + code_block(r.get("command", ""), "bash")
    out += ["", f"**{t['expected']}{punct}**", "", quote(r.get("expected_result"), lang),
            "", f"**{t['actual']}{punct}**", "", quote(r.get("actual_result"), lang)]
    lim = r.get("limitations") or f.get("limitations")
    if lim:
        out += ["", f"**{t['limitations']}{punct}**", "", quote(lim, lang)]
    return out


def render_stability(f, lang):
    t = TXT[lang]
    st = f.get("stability") or {}
    if not st:
        return []
    punct = "：" if lang == "zh" else ":"
    records = [r for r in (st.get("run_records") or []) if isinstance(r, dict)]
    passed = sum(1 for r in records if r.get("outcome") == "PASS")
    item, content = item_content(lang)
    out = [f"**{t['stability']}{punct}**", "", f"| {item} | {content} |", "|---|---|"]
    rows = [(t["st_status"], st.get("status")), (t["st_kind"], st.get("kind")),
            (t["st_completed"], len(records)), (t["st_passed"], passed)]
    out += [f"| {cell(k, lang)} | {cell(v, lang)} |" for k, v in rows]
    if records:
        out += ["", "| " + " | ".join(t["run_hdr"]) + " |", "|" + "---|" * len(t["run_hdr"])]
        for i, rec in enumerate(records, 1):
            vals = [i, rec.get("seed"), rec.get("exit_code"), rec.get("outcome"),
                    rec.get("duration_seconds"), rec.get("environment"),
                    rec.get("output_log"), rec.get("output_sha256")]
            out.append("| " + " | ".join(cell(v, lang) for v in vals) + " |")
    if st.get("summary"):
        out += ["", f"**{t['st_summary']}{punct}**", "", quote(st.get("summary"), lang)]
    return out


def render_cross_validation(f, lang):
    cv = f.get("cross_validation") or {}
    if not cv:
        return []
    t = TXT[lang]
    punct = "：" if lang == "zh" else ":"
    hdr = t["cv_hdr"]
    vals = [cv.get("status"), cv.get("method"), cv.get("independent_from_primary"),
            cv.get("result"), cv.get("evidence_files")]
    return [f"**{t['cv']}{punct}**", "", "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr),
            "| " + " | ".join(cell(v, lang) for v in vals) + " |"]


def render_finding_detail(data, f, kind, lang):
    t = TXT[lang]
    punct = "：" if lang == "zh" else ":"
    out = [f"### {f.get('id', '')}", "",
           f"**{t['lbl_name']}{punct}**", "", quote(f.get("name"), lang), "",
           f"**{t['lbl_objective']}{punct}** `{objective_label(f.get('attack_objective'), lang)}`", "",
           f"**{t['lbl_description']}{punct}**", "", quote(f.get("description"), lang)]
    if f.get("source_anchors"):
        out += ["", f"**{t['lbl_anchors']}{punct}**", "", quote(f.get("source_anchors"), lang)]
    out += ["", f"**{t['lbl_tools']}{punct}**", ""] + render_tools_table(finding_runs(data, kind), lang)
    out += ["", f"**{t['lbl_result']}{punct}**", "", quote(f.get("detection_result"), lang),
            "", f"**{t['lbl_impact']}{punct}**", "", quote(f.get("security_impact"), lang),
            "", f"**{t['lbl_severity']}{punct}** `{severity(f.get('severity'), lang)}`"]
    if f.get("fix_recommendation"):
        out += ["", f"**{t['lbl_fix']}{punct}**", "", quote(f.get("fix_recommendation"), lang)]
    out += [""] + render_reproduction(f, lang)
    stability = render_stability(f, lang)
    if stability:
        out += [""] + stability
    cross = render_cross_validation(f, lang)
    if cross:
        out += [""] + cross
    out += [""]
    return out


def render_section(data, kind, lang):
    """One findings chapter: '# N. title' + '## detailed records' only (the
    global finding-overview table replaces the per-chapter summary tables)."""
    t = TXT[lang]
    fs = findings_of(data, kind)
    out = [f"# {t[kind]}", "", f"## {t[kind + '_det']}", ""]
    if not fs:
        out += [t["no_findings"], ""]
        return out
    for i, f in enumerate(fs):
        if i:
            out += ["***", ""]
        out += render_finding_detail(data, f, kind, lang)
    return out


def basis_from_findings(fs, lang):
    counts = {s: sum(1 for f in fs if f.get("severity") == s) for s in SEVERITIES_DESC}
    if not any(counts.values()):
        return TXT[lang]["basis_none"]
    args = {"n": len(fs), "a": counts["Severe"], "b": counts["High"],
            "c": counts["Medium"], "d": counts["Low"]}
    return TXT[lang]["basis_fmt"].format(**args)


def rating_level_basis(data, kind, lang):
    raw = (data.get("ratings", {}) or {}).get(kind, "PENDING")
    if isinstance(raw, dict):
        level = severity(raw.get("level", "PENDING"), lang)
        basis = loc(raw.get("basis"), lang)
    else:
        level = severity(raw or "PENDING", lang)
        basis = ""
    if not basis:
        fs = findings_of(data, kind) if kind in PREFIXES else \
            [f for k in PREFIXES for f in findings_of(data, k)]
        basis = basis_from_findings(fs, lang)
    return level, basis


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections the templates place right after chapter 1."""
    t = TXT[lang]
    punct = "：" if lang == "zh" else ":"
    all_findings = [(k, f) for k in ("design", "proof", "code") for f in findings_of(data, k)]
    tools = derive_tools(data)

    out = [f"## {t['overview']}", "", "| " + " | ".join(t["ohdr"]) + " |", ALIGN_OVERVIEW]
    for kind, f in all_findings:
        vals = [f.get("id"), t["cat"][kind], f.get("name"), objective_label(f.get("attack_objective"), lang),
                tools_text(data, kind, lang), f.get("detection_result"), severity(f.get("severity"), lang),
                (f.get("reproduction") or {}).get("entry_file")]
        out.append("| " + " | ".join(cell(v, lang) for v in vals) + " |")

    out += ["", f"## {t['tools_sum']}", "", "| " + " | ".join(t["thdr"]) + " |", ALIGN_TOOLS]
    for tool in tools:
        result_txt = "; ".join(tool["results"][:3])
        if len(tool["results"]) > 3:
            result_txt += " (+{})".format(len(tool["results"]) - 3)
        if tool["evidence"]:
            result_txt += ("；" if lang == "zh" else "; ") + t["evidence_lbl"] + ": " + ", ".join(tool["evidence"])
        vals = [tool["name"], tool["version"], ", ".join(t["km"][k] for k in tool["kinds"]),
                len(tool["issues"]), ", ".join(tool["issues"]), result_txt]
        out.append("| " + " | ".join(cell(v, lang) for v in vals) + " |")

    a = data.get("algorithm", {}) or {}
    out += ["", f"## {t['conclusion']}", "", f"**{loc(a.get('name'), lang)}**", ""]
    out.append(f"**{t['lbl_risk']}{punct}**")
    for kind in ("design", "proof", "code", "overall"):
        level, basis = rating_level_basis(data, kind, lang)
        line = f"- {t['dim'][kind]}{punct} `{level}`"
        if basis:
            line += f"（{basis}）" if lang == "zh" else f" ({basis})"
        out.append(line)
    ordered = sorted(all_findings, key=lambda kf: (SEV_RANK.get(kf[1].get("severity"), 99),
                                                   str(kf[1].get("id", ""))))
    issues = [f"{f.get('id', '')} {loc(f.get('name'), lang)}".strip() for _, f in ordered[:5]]
    out += ["", f"**{t['lbl_main_findings']}{punct}**", ""]
    out += [f"{i}. {x}" for i, x in enumerate(issues, 1)] or ["1. —"]
    main_tools = [loc(x["name"], lang) for x in tools[:5]]
    out += ["", f"**{t['lbl_main_tools']}{punct}**", ""]
    out += [f"{i}. {x}" for i, x in enumerate(main_tools, 1)] or ["1. —"]
    out += ["", f"**{t['lbl_summary']}{punct}**", "", quote(data.get("conclusion"), lang)]
    joiner = "、" if lang == "zh" else ", "
    tracks = joiner.join(TRACK_LABELS[track][1 if lang == "en" else 0] for track in TRACKS)
    out += ["", f"**{t['lbl_tracks']}{punct}** {tracks}", ""]
    return out


def render(data, lang):
    out = render_header_basic(data, lang)
    out += ["", "***", ""]
    out += render_summary_block(data, lang)
    for kind in ("design", "proof", "code"):
        out += ["", "***", ""] + render_section(data, kind, lang)
    return "\n".join(out).rstrip() + "\n"


def _safe_name(name):
    """Same guard as validate_manifest.safe_name (inlined; no validator call)."""
    return (isinstance(name, str) and bool(name.strip()) and name == name.strip()
            and name not in ('.', '..') and not any(c in name for c in '/\\\r\n\x00')
            and not any(ord(c) < 32 or ord(c) == 127 for c in name))


def report_slug(name):
    if not _safe_name(name):
        raise ValueError('algorithm.name must be nonempty and safe before rendering')
    # Preserve exact safe names; hash lossy normalization to prevent collisions.
    if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,99}', name) and name not in ('.', '..'):
        return name
    stem = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60].strip('-') or 'hash-signature'
    return f'{stem}-{hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]}'


def _inside(child, parent):
    child, parent = str(child), str(parent)
    try:
        return os.path.commonpath([child, parent]) == parent
    except ValueError:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest')
    ap.add_argument('--lang', choices=('zh', 'en', 'both'), default='both')
    ap.add_argument('--output-dir')
    args = ap.parse_args()
    path = Path(args.manifest).resolve(strict=True)
    data = json.loads(path.read_text(encoding='utf-8'))
    name = (data.get('algorithm') or {}).get('name')
    if not _safe_name(name):
        ap.exit(1, 'algorithm.name must be nonempty and safe before rendering; verify source and set name\n')
    out = Path(args.output_dir).resolve() if args.output_dir else path.parent
    if not _inside(out, path.parent):
        ap.error('output-dir must be inside the case')
    out.mkdir(parents=True, exist_ok=True)
    slug = report_slug(name)
    langs = ('zh', 'en') if args.lang == 'both' else (args.lang,)
    targets = [out / f'{slug}_security_assessment_report_{lang}.md' for lang in langs]
    for target in targets:
        if target.is_symlink():
            ap.error(f'report symlink forbidden: {target}; preserve previous report')
    for lang, target in zip(langs, targets):
        target.write_text(render(data, lang), encoding='utf-8')
        print(target)


if __name__ == '__main__':
    main()
