#!/usr/bin/env python3
"""Render PQKE assessment manifests into the flat report layout shared by
assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.

The manifest input schema is unchanged. Domain derivations are kept: the tool
usage summary aggregates the manifest `tools` list against findings (by tool
kind plus parameter-set binding), risk levels follow the coverage-ordered
rules, finding stability records and independent cross-validation evidence are
rendered per finding, and reproduction sources are inlined only after SHA-256
re-verification against the case directory.  The status marker is the fixed
template placeholder: validate_manifest is no longer called and no FINAL gate
is computed here.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
from pathlib import Path
from _common import read_manifest, safe_name

SEVERITIES_DESC = ["Severe", "High", "Medium", "Low"]
SEVERITY_ZH = {"Severe": "严重", "High": "高", "Medium": "中", "Low": "低",
               "PENDING": "暂不评级（评测未完成）", "NOT_APPLICABLE": "不适用（有来源支持）"}
ALIGN_OVERVIEW = "| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |"
ALIGN_TOOLS = "| :--- | :--- | :--- | -----: | :----- | :--- |"
DIM_OF_KIND = {"EXTERNAL_ATTACK_ESTIMATOR": "design", "SELF_AUTHORED_ESTIMATOR": "design",
               "FORMAL_PROOF": "proof", "IMPLEMENTATION_AUDIT": "code"}
STABILITY_TOOL = {
    "zh": {"deterministic": "确定性复现脚本/KAT", "stochastic": "随机化攻击脚本",
           "estimator": "安全强度估计器", "formal": "形式化验证工具",
           "side_channel": "侧信道采集与分析", "fuzzing": "模糊测试器"},
    "en": {"deterministic": "Deterministic reproduction script / KAT",
           "stochastic": "Stochastic attack script", "estimator": "Security strength estimator",
           "formal": "Formal verification tool",
           "side_channel": "Side-channel acquisition and analysis", "fuzzing": "Fuzzer"},
}
SCOPES = {
    "FULL_PARAMETERS": ("全参数", "Full parameters"),
    "REDUCED_INSTANCE": ("缩小实例", "Reduced instance"),
    "IMPLEMENTATION_HARNESS": ("实现 harness", "Implementation harness"),
    "ESTIMATOR_REPRODUCTION": ("估计器复现", "Estimator reproduction"),
    "FORMAL_MODEL": ("形式模型", "Formal model"),
}
DIM_RISK_NAMES = {
    "zh": {"design": "算法设计安全", "proof": "形式化证明安全", "code": "算法代码安全", "overall": "综合风险"},
    "en": {"design": "Algorithm Design", "proof": "Formal Proof", "code": "Implementation Code", "overall": "Overall Risk"},
}
DIM_CATEGORIES = {
    "zh": {"design": "设计安全", "proof": "形式化证明", "code": "代码实现"},
    "en": {"design": "Design", "proof": "Formal Proof", "code": "Implementation"},
}
KIND_ANALYSIS = {
    "zh": {"design": "设计分析", "proof": "形式化证明", "code": "代码分析"},
    "en": {"design": "Design Analysis", "proof": "Formal Verification", "code": "Code Analysis"},
}
TXT = {
    "zh": {
        "title_suffix": "安全评估报告",
        "title_fallback": "后量子密钥交换安全评测报告",
        "intro": ("本报告面向单个后量子密钥交换构造（KEM、AKE 及混合路由），按授权评测口径优先评测目标密钥/"
                  "会话密钥恢复、挑战攻击（IND-CPA/IND-CCA）、会话攻击（含前向安全与 UKS/KCI）、正确性与失败概率"
                  "（DFR）、具体安全强度、形式化证明和代码安全。每个最终问题必须包含哈希核验的可执行复现代码、"
                  "循环稳定性验证和可审计证据；FINAL 仅表示结构门禁通过，不构成密码学认证。"),
        "status": "**{DRAFT / 待验证 | FINAL}**",
        "basic": "1. 算法基本信息",
        "overview": "问题总览",
        "tools_sum": "工具使用汇总",
        "conclusion": "评估结论",
        "design": "2. 算法设计安全问题及检测工具", "design_det": "设计问题详细记录",
        "proof": "3. 形式化证明问题及检测工具", "proof_det": "形式化证明问题详细记录",
        "code": "4. 算法代码安全问题及检测工具", "code_det": "代码问题详细记录",
        "lbl_risk": "风险等级", "lbl_main_findings": "主要问题", "lbl_main_tools": "主要检测工具",
        "lbl_summary": "评测结论",
        "pending": "暂不评级（评测未完成）", "not_applicable": "不适用（有来源支持）",
        "manual": "人工分析/未运行工具",
        "no_issue_complete": "未登记影响该维度安全结论的问题；完整覆盖不等于已证明安全",
        "no_issue_incomplete": "评测未完成，不能据此认定无问题",
        "repro": "复现代码与执行结果", "scope": "复现范围", "entry": "入口文件",
        "src_sha": "复现源码 SHA-256", "command": "运行命令", "repro_source": "复现源码",
        "expected": "预期结果", "actual": "实际结果", "evidence": "证据文件",
        "stability": "稳定性与循环复核", "cv": "独立交叉验证",
        "item": "项目", "content": "内容",
        "lbl_name": "问题名称", "lbl_game": "攻击目标（目标游戏）", "lbl_target": "目标版本/参数",
        "lbl_anchor": "来源锚点", "lbl_relation": "涉及困难关系/安全假设", "lbl_tools": "检测工具",
        "lbl_result": "检测结论", "lbl_complexity": "攻击复杂度", "lbl_impact": "安全影响",
        "lbl_severity": "严重程度", "lbl_fix": "修复建议",
        "lbl_mode": "验证模式", "lbl_runs": "要求重复次数", "lbl_stab_ev": "稳定性证据",
        "lbl_cv_ev": "独立核验证据",
    },
    "en": {
        "title_suffix": "Security Assessment Report",
        "title_fallback": "Post-Quantum Key Exchange Security Assessment Report",
        "intro": ("This report assesses a single post-quantum key-exchange construction (KEM, AKE and hybrid "
                  "routes) under an authorized evaluation scope, prioritizing target key/session-key recovery, "
                  "challenge attacks (IND-CPA/IND-CCA), session attacks (including forward secrecy and UKS/KCI), "
                  "correctness and failure probability (DFR), concrete security strength, formal proof, and code "
                  "security. Every final finding must include hash-verified executable reproduction code, repeated "
                  "stability validation, and auditable evidence; FINAL only marks a structural gate and is never a "
                  "cryptographic certification."),
        "status": "**{DRAFT / PENDING VERIFICATION | FINAL}**",
        "basic": "1. Algorithm Basic Information",
        "overview": "Finding Overview",
        "tools_sum": "Tool Usage Summary",
        "conclusion": "Assessment Conclusion",
        "design": "2. Algorithm Design Security Findings and Detection Tools",
        "design_det": "Detailed Design Finding Records",
        "proof": "3. Formal Proof Security Findings and Detection Tools",
        "proof_det": "Detailed Formal-Proof Finding Records",
        "code": "4. Algorithm Code Security Findings and Detection Tools",
        "code_det": "Detailed Code Finding Records",
        "lbl_risk": "Risk Levels", "lbl_main_findings": "Main Findings", "lbl_main_tools": "Main Tools",
        "lbl_summary": "Assessment Conclusion",
        "pending": "Pending (assessment incomplete)", "not_applicable": "Not applicable (source-backed)",
        "manual": "Manual analysis / tool not executed",
        "no_issue_complete": "No finding was recorded that affects the security conclusion for this dimension; "
                             "complete coverage does not prove security.",
        "no_issue_incomplete": "Assessment is incomplete; absence of findings is not evidence of security.",
        "repro": "Reproduction Code and Execution Result", "scope": "Reproduction Scope", "entry": "Entry File",
        "src_sha": "Reproduction Source SHA-256", "command": "Command", "repro_source": "Reproduction Source",
        "expected": "Expected Result", "actual": "Actual Result", "evidence": "Evidence Files",
        "stability": "Stability and Repeated Validation", "cv": "Independent Cross-Validation",
        "item": "Item", "content": "Content",
        "lbl_name": "Finding Name", "lbl_game": "Attack Objective (Target Game)",
        "lbl_target": "Target Version/Parameters", "lbl_anchor": "Source Anchor",
        "lbl_relation": "Hardness Relation / Assumption", "lbl_tools": "Tools",
        "lbl_result": "Detection Conclusion", "lbl_complexity": "Attack Complexity",
        "lbl_impact": "Security Impact", "lbl_severity": "Severity", "lbl_fix": "Remediation",
        "lbl_mode": "Validation Mode", "lbl_runs": "Required Runs", "lbl_stab_ev": "Stability Evidence",
        "lbl_cv_ev": "Independent Check Evidence",
    },
}


def obj(value):
    return value if isinstance(value, dict) else {}


def seq(value):
    return value if isinstance(value, list) else []


def fmt(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def loc(value, lang):
    if value is None:
        return ""
    if isinstance(value, dict):
        if lang in value:
            return str(value.get(lang) or "")
        if "en" in value:
            return str(value.get("en") or "")
        if "zh" in value:
            return str(value.get("zh") or "")
        return fmt(value)
    if isinstance(value, list):
        return ", ".join(loc(x, lang) for x in value)
    return str(value)


def cell(value, lang):
    return loc(value, lang).replace("|", "\\|").replace("\n", "<br>")


def quote(value, lang):
    text = loc(value, lang).strip() or "—"
    return "\n".join("> " + line if line else ">" for line in text.splitlines())


def code_block(content, language=""):
    content = str(content or "")
    fence = "````" if "```" in content else "```"
    return [f"{fence}{language}", content.rstrip(), fence]


def yesno(value, lang):
    zh = lang == "zh"
    if value is True:
        return "是" if zh else "Yes"
    if value is False:
        return "否" if zh else "No"
    return "—"


def severity(value, lang):
    if not value or value == "PENDING":
        return SEVERITY_ZH["PENDING"] if lang == "zh" else "Pending (assessment incomplete)"
    if value == "NOT_APPLICABLE":
        return SEVERITY_ZH["NOT_APPLICABLE"] if lang == "zh" else "Not applicable (source-backed)"
    return SEVERITY_ZH.get(value, value) if lang == "zh" else value


def scope_text(value, lang):
    pair = SCOPES.get(value)
    if pair is None:
        return str(value) if value else "—"
    return pair[0 if lang == "zh" else 1]


def coverage_of(data, dimension):
    return obj(data.get("coverage")).get(dimension)


def findings_of(data, dimension):
    return [f for f in seq(obj(data.get("findings")).get(dimension)) if isinstance(f, dict)]


def all_findings(data):
    return [(dimension, f) for dimension in ("design", "proof", "code")
            for f in findings_of(data, dimension)]


def empty_summary(data, dimension, lang):
    state = coverage_of(data, dimension)
    if state == "NOT_APPLICABLE":
        return ("来源支持该维度不适用；仍须人工核实" if lang == "zh"
                else "Source-justified not applicable; human verification still required.")
    if state == "COMPLETE":
        return TXT[lang]["no_issue_complete"]
    return TXT[lang]["no_issue_incomplete"]


def ref_path(ref):
    return str(ref["path"]) if isinstance(ref, dict) and ref.get("path") else ""


# ------------------------------------------------------- evidence verification
# Local, Python 3.7-compatible equivalents of _common.digest / case_file /
# check_evidence (_common.case_file relies on Path.is_relative_to, 3.9+).
# Semantics are identical: case-relative POSIX paths only, no traversal, no
# symlinks, containment inside the case directory, regular files, SHA-256 re-
# verification before any reproduction source is inlined.

def local_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def local_case_file(case, relative, must_exist=True):
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("evidence path must be a case-relative POSIX file path")
    rel = Path(relative)
    if rel.is_absolute() or any(p in ("", ".", "..") for p in relative.split("/")):
        raise ValueError("absolute or traversing evidence path")
    base = Path(os.path.abspath(str(case)))
    current = base
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink in evidence path")
    result = current.resolve(strict=must_exist) if must_exist else current.resolve()
    root = os.path.normcase(str(base) + os.sep)
    if not os.path.normcase(str(result)).startswith(root):
        raise ValueError("evidence path escapes case")
    if must_exist and not result.is_file():
        raise ValueError("evidence is not a regular file")
    return result


def local_check_evidence(case, record):
    if not isinstance(record, dict):
        return False
    declared = record.get("sha256")
    if not isinstance(declared, str) or len(declared) != 64:
        return False
    try:
        return local_digest(local_case_file(case, record.get("path"))) == declared.lower()
    except (OSError, ValueError):
        return False


def structure_paths(refs):
    out = []
    for ref in refs:
        path = ref_path(ref)
        if path:
            out.append(path)
    return out


def finding_paths(f):
    st = obj(f.get("stability"))
    return structure_paths([f.get("evidence"), f.get("independent_check"), st.get("evidence")])


# ---------------------------------------------------------------- tool linkage

def manifest_tools(data):
    return [t for t in seq(data.get("tools")) if isinstance(t, dict) and t.get("name")]


def finding_hay(f):
    """Free text of a finding used for parameter-set id matching."""
    return " ".join(str(x) for x in (f.get("target"), f.get("input_parameters"),
                                     obj(f.get("repro")).get("input_parameters"),
                                     f.get("source_anchor"), f.get("id")))


def tool_binding(data, tool):
    pid = tool.get("parameter_id")
    if pid is None:
        return None
    for p in seq(obj(data.get("algorithm")).get("parameter_sets")):
        if isinstance(p, dict) and p.get("id") == pid:
            return pid, p.get("parameters")
    return pid, None


def tool_matches(tool, f, kind, data):
    """A manifest tool is credited to a finding when its kind maps to the
    finding dimension and its parameter_id binds to the finding: either the
    parameter-set id appears in the finding text, or the declared parameter
    values equal the reproduction input parameters."""
    if DIM_OF_KIND.get(tool.get("kind"), "design") != kind:
        return False
    binding = tool_binding(data, tool)
    if binding is None:
        return True
    pid, params = binding
    if pid and str(pid) in finding_hay(f):
        return True
    repro_params = obj(f.get("repro")).get("input_parameters")
    return bool(repro_params) and params is not None and repro_params == params


def tool_result_text(tool):
    status = str(tool.get("status") or "")
    if not status:
        return ""
    code = tool.get("exit_code")
    if isinstance(code, int) and not isinstance(code, bool):
        return f"{status} (exit {code})"
    return status


def derive_tools(data):
    """Aggregate (name, version) -> analysis kinds, associated finding ids and
    overall run results.  Sources: per-finding explicit `tools` entries, then
    the manifest-level `tools` list matched to findings via tool_matches();
    manifest tools without a finding keep a zero count."""
    agg = {}
    order = []

    def record(name, version):
        key = (str(name or ""), str(version or ""))
        if key not in agg:
            agg[key] = {"name": name, "version": version,
                        "kinds": set(), "issues": set(), "results": set()}
            order.append(key)
        return agg[key]

    for kind in ("design", "proof", "code"):
        for f in findings_of(data, kind):
            fid = str(f.get("id") or "—")
            for tool in seq(f.get("tools")):
                if not isinstance(tool, dict) or not tool.get("name"):
                    continue
                rec = record(tool.get("name"), tool.get("version"))
                rec["kinds"].add(kind)
                rec["issues"].add(fid)
                if tool.get("result"):
                    rec["results"].add(loc(tool.get("result"), "en"))
            for tool in manifest_tools(data):
                if tool_matches(tool, f, kind, data):
                    rec = record(tool.get("name"), tool.get("version"))
                    rec["kinds"].add(kind)
                    rec["issues"].add(fid)
                    result = tool_result_text(tool)
                    if result:
                        rec["results"].add(result)
    for tool in manifest_tools(data):
        rec = record(tool.get("name"), tool.get("version"))
        result = tool_result_text(tool)
        if result:
            rec["results"].add(result)
    return [agg[k] for k in order]


def finding_tool_names(f, kind, data, lang):
    """Tool names credited to one finding: explicit per-finding `tools`, then
    matched manifest tools, then the stability-track label, else manual."""
    names = [str(t.get("name")) for t in seq(f.get("tools"))
             if isinstance(t, dict) and t.get("name")]
    if not names:
        names = [str(t.get("name")) for t in manifest_tools(data) if tool_matches(t, f, kind, data)]
    if names:
        return names
    label = STABILITY_TOOL[lang].get(obj(f.get("stability")).get("kind"), "")
    return [label] if label else [TXT[lang]["manual"]]


def render_finding_tools(f, kind, data, lang):
    zh = lang == "zh"
    labels = {
        "zh": {"name": "工具名称", "version": "工具版本", "kind": "工具类别", "parameter_id": "参数集",
               "component_id": "组件", "status": "状态", "exit_code": "退出码", "evidence": "证据文件"},
        "en": {"name": "Tool", "version": "Version", "kind": "Tool Kind", "parameter_id": "Parameter Set",
               "component_id": "Component", "status": "Status", "exit_code": "Exit Code",
               "evidence": "Evidence Files"},
    }[lang]
    explicit = [t for t in seq(f.get("tools")) if isinstance(t, dict) and t.get("name")]
    matched = [t for t in manifest_tools(data) if tool_matches(t, f, kind, data)]
    rows = []
    for i, tool in enumerate(explicit + matched, 1):
        prefix = "" if i == 1 else (f"工具 {i} - " if zh else f"Tool {i} - ")
        pairs = [(labels["name"], tool.get("name")), (labels["version"], tool.get("version")),
                 (labels["kind"], tool.get("kind")), (labels["parameter_id"], tool.get("parameter_id")),
                 (labels["component_id"], tool.get("component_id")), (labels["status"], tool.get("status")),
                 (labels["exit_code"], tool.get("exit_code")),
                 (labels["evidence"], structure_paths([tool.get("evidence")]))]
        for label, value in pairs:
            if value is None or value == "" or value == []:
                continue
            rows.append(f"| {prefix}{label} | {cell(value, lang)} |")
    if not rows:
        label = STABILITY_TOOL[lang].get(obj(f.get("stability")).get("kind"), "") or TXT[lang]["manual"]
        return [label]
    return [f"| {TXT[lang]['item']} | {TXT[lang]['content']} |", "|---|---|"] + rows


# -------------------------------------------------------------- finding detail

def inline_source(repro, case, lang):
    zh = lang == "zh"
    code = ("PENDING：复现源码缺失或哈希不符" if zh
            else "PENDING: missing or unsafe reproduction source (missing or hash mismatch)")
    if local_check_evidence(case, repro.get("source")):
        try:
            path = local_case_file(case, repro["source"]["path"])
            if path.stat().st_size <= 262144:
                code = path.read_text(encoding="utf-8")
            else:
                code = ("PENDING：复现源码超过 256 KiB 内联上限" if zh
                        else "PENDING: reproduction source exceeds the 256 KiB inline limit")
        except (OSError, ValueError, UnicodeError):
            pass
    return code


def command_text(command):
    if isinstance(command, list) and command and all(isinstance(x, str) for x in command):
        try:
            return shlex.join(command)
        except AttributeError:  # Python < 3.8
            return " ".join("'" + x.replace("'", "'\\''") + "'" for x in command)
    return "PENDING"


def render_reproduction(f, lang, case):
    zh = lang == "zh"
    t = TXT[lang]
    punct = "：" if zh else ":"
    r = obj(f.get("repro"))
    source = obj(r.get("source"))
    out = [f"**{t['repro']}{punct}**", "",
           f"| {t['item']} | {t['content']} |", "|---|---|",
           f"| {t['scope']} | {cell(scope_text(r.get('scope'), lang), lang)} |",
           f"| {t['entry']} | {cell(source.get('path'), lang)} |",
           f"| {t['src_sha']} | `{source.get('sha256', '')}` |",
           f"| {t['evidence']} | {cell('<br>'.join(finding_paths(f)) or '—', lang)} |"]
    out += ["", f"**{t['command']}{punct}**", ""] + code_block(command_text(r.get("command")))
    code = inline_source(r, case, lang)
    widest = max((len(run) for run in re.findall(r"`+", code)), default=0)
    marker = "`" * max(3, widest + 1)
    out += ["", f"**{t['repro_source']}{punct}** {cell(source.get('path'), lang)}", "",
            marker + "text", code.rstrip(), marker]
    out += ["", f"**{t['expected']}{punct}**", "", quote(r.get("expected"), lang),
            "", f"**{t['actual']}{punct}**", "", quote(r.get("actual"), lang)]
    return out


def render_stability(f, lang):
    zh = lang == "zh"
    t = TXT[lang]
    punct = "：" if zh else ":"
    st = obj(f.get("stability"))
    kind = st.get("kind")
    gloss = STABILITY_TOOL[lang].get(kind, "")
    if kind and gloss:
        kind_text = f"{kind}（{gloss}）" if zh else f"{kind} ({gloss})"
    else:
        kind_text = kind or "—"
    evidence = obj(st.get("evidence"))
    ev_text = evidence.get("path") or "—"
    if evidence.get("sha256"):
        ev_text = ev_text + (f"（SHA-256 {evidence['sha256']}）" if zh
                             else f" (SHA-256 {evidence['sha256']})")
    runs = st.get("runs")
    rows = [(t["lbl_mode"], kind_text),
            (t["lbl_runs"], runs if runs is not None else "—"),
            (t["lbl_stab_ev"], ev_text)]
    out = [f"**{t['stability']}{punct}**", "", f"| {t['item']} | {t['content']} |", "|---|---|"]
    out += [f"| {cell(k, lang)} | {cell(v, lang)} |" for k, v in rows]
    records = st.get("run_records")
    if isinstance(records, list) and records:
        run_hdr = (["Run", "Seed", "退出码", "成功", "耗时(s)", "stdout SHA-256", "stderr SHA-256", "证据"] if zh
                   else ["Run", "Seed", "Exit Code", "Success", "Runtime(s)", "stdout SHA-256",
                         "stderr SHA-256", "Evidence"])
        out += ["", "| " + " | ".join(run_hdr) + " |", "|" + "---|" * len(run_hdr)]
        for rec in records:
            rec = rec if isinstance(rec, dict) else {}
            files = rec.get("evidence_files")
            files_text = ", ".join(structure_paths(files)) if isinstance(files, list) else ref_path(rec.get("evidence"))
            vals = [rec.get("run_id"), rec.get("seed"), rec.get("exit_code"), rec.get("success"),
                    rec.get("runtime_seconds"), rec.get("stdout_sha256"), rec.get("stderr_sha256"), files_text]
            out.append("| " + " | ".join(cell(v, lang) for v in vals) + " |")
    iv = f.get("independent_check")
    if isinstance(iv, dict) and iv.get("path"):
        out += ["", f"**{t['cv']}{punct}**", "", f"| {t['item']} | {t['content']} |", "|---|---|",
                f"| {t['lbl_cv_ev']} | {cell(iv.get('path'), lang)} |",
                f"| SHA-256 | `{iv.get('sha256', '')}` |"]
    return out


def render_finding_detail(f, kind, data, lang, case):
    zh = lang == "zh"
    t = TXT[lang]
    punct = "：" if zh else ":"
    r = obj(f.get("repro"))
    out = [f"### {f.get('id', 'unverified')}", "",
           f"**{t['lbl_name']}{punct}**", "", quote(f.get("name"), lang), "",
           f"**{t['lbl_game']}{punct}** `{f.get('game', '')}`", ""]
    target = f.get("target") or f.get("input_parameters") or r.get("input_parameters")
    if target:
        out += [f"**{t['lbl_target']}{punct}** `{cell(target, lang)}`", ""]
    if f.get("source_anchor"):
        out += [f"**{t['lbl_anchor']}{punct}** `{f.get('source_anchor', '')}`", ""]
    if f.get("relation") or f.get("assumption"):
        out += ["", f"**{t['lbl_relation']}{punct}**", "",
                quote(f.get("relation") or f.get("assumption"), lang)]
    out += ["", f"**{t['lbl_tools']}{punct}**", ""] + render_finding_tools(f, kind, data, lang)
    out += ["", f"**{t['lbl_result']}{punct}**", "", quote(r.get("actual"), lang)]
    ac = f.get("attack_complexity") or {}
    if ac:
        hdr = ["指标", "结果"] if zh else ["Metric", "Result"]
        rows = [("经典时间复杂度" if zh else "Classical Time", ac.get("classical_time")),
                ("经典空间复杂度" if zh else "Classical Space", ac.get("classical_space")),
                ("量子时间复杂度" if zh else "Quantum Time", ac.get("quantum_time")),
                ("量子空间复杂度" if zh else "Quantum Space", ac.get("quantum_space"))]
        out += ["", f"**{t['lbl_complexity']}{punct}**", "", "| " + " | ".join(hdr) + " |", "|---|---|"]
        out += [f"| {cell(k, lang)} | {cell(v, lang)} |" for k, v in rows]
    out += ["", f"**{t['lbl_impact']}{punct}**", "",
            quote(f.get(f"impact_{lang}") or f.get("impact") or f.get("impact_en"), lang),
            "", f"**{t['lbl_severity']}{punct}** `{severity(f.get('severity'), lang)}`"]
    if f.get("fix_recommendation"):
        out += ["", f"**{t['lbl_fix']}{punct}**", "", quote(f.get("fix_recommendation"), lang)]
    out += [""] + render_reproduction(f, lang, case) + [""] + render_stability(f, lang) + [""]
    return out


def render_section(data, kind, lang, case):
    """One findings chapter: '# N. title' + '## detailed records' only (the
    global finding-overview table replaces the per-chapter summary tables)."""
    t = TXT[lang]
    fs = findings_of(data, kind)
    out = [f"# {t[kind]}", "", f"## {t[kind + '_det']}", ""]
    if not fs:
        out += [empty_summary(data, kind, lang), ""]
        return out
    for i, f in enumerate(fs):
        if i:
            out += ["***", ""]
        out += render_finding_detail(f, kind, data, lang, case)
    return out


# ------------------------------------------------------------------ risk logic

def dimension_risk(data, kind):
    state = coverage_of(data, kind)
    if state == "NOT_APPLICABLE":
        return "NOT_APPLICABLE"
    if state != "COMPLETE":
        return "PENDING"
    return highest(findings_of(data, kind)) or "Low"


def overall_risk(data):
    levels = [dimension_risk(data, k) for k in ("design", "proof", "code")]
    if all(level == "NOT_APPLICABLE" for level in levels):
        return "NOT_APPLICABLE"
    if any(level == "PENDING" for level in levels):
        return "PENDING"
    return highest([f for _, f in all_findings(data)]) or "Low"


def risk_basis(data, kind, lang):
    zh = lang == "zh"
    if kind == "overall":
        return ("需人工审查密码学结论；完整覆盖不等于已证明安全" if zh else
                "Cryptographic conclusions require human review; complete coverage does not prove security")
    state = coverage_of(data, kind)
    if state == "NOT_APPLICABLE":
        return "来源支持不适用；仍须人工核实" if zh else "Source-justified not applicable; human verification required"
    if state == "COMPLETE":
        return ("覆盖状态 COMPLETE；完整覆盖不等于已证明安全，仍须人工密码学复核" if zh else
                "Coverage COMPLETE; complete coverage does not prove security; human cryptographic review required")
    return "覆盖状态未完成" if zh else "Coverage incomplete"


def risk_line_basis(data, kind, lang):
    zh = lang == "zh"
    if kind == "overall":
        entries = all_findings(data)
    else:
        entries = findings_of(data, kind)
    top = highest(entries)
    counts = (f"问题数 {len(entries)}" if zh else f"{len(entries)} finding(s)")
    if top:
        counts += (f"，最高问题等级 {severity(top, lang)}" if zh
                   else f", highest severity {severity(top, lang)}")
    joiner = "；" if zh else "; "
    return counts + joiner + risk_basis(data, kind, lang)


def highest(findings):
    return next((level for level in SEVERITIES_DESC
                 if any(obj(f).get("severity") == level for f in findings)), "")


# -------------------------------------------------------------- report assembly

def report_title(data, lang):
    t = TXT[lang]
    return t["title_fallback"]


def render_header_basic(data, lang):
    zh = lang == "zh"
    t = TXT[lang]
    a = obj(data.get("algorithm"))
    params = ", ".join(str(p.get("id")) for p in seq(a.get("parameter_sets"))
                       if isinstance(p, dict) and p.get("id")) or "—"
    fields = (["算法名称", "算法类别（KEM / AKE / 混合路由）", "数学基础（困难关系族）", "算法版本",
               "参数集", "声称游戏", "安全目标", "是否声称证明", "是否提供实现"] if zh else
              ["Algorithm Name", "Algorithm Category / Route (KEM / AKE / Hybrid)",
               "Mathematical Basis (Hardness Family)", "Algorithm Version", "Parameter Sets",
               "Claimed Games", "Security Goals", "Proof Claimed", "Implementation Provided"])
    vals = [a.get("name"), a.get("route"), a.get("family"), a.get("version"),
            params, a.get("claimed_games"), a.get("security_goals"),
            yesno(a.get("proof_claimed"), lang), yesno(a.get("has_implementation"), lang)]
    out = [f"# {report_title(data, lang)}", "", f"> {t['intro']}", "", t["status"], "", "***", "",
           f"# {t['basic']}", "",
           f"| {t['item']} | {t['content']} |", "|---|---|"]
    out += [f"| {k} | {cell(v, lang)} |" for k, v in zip(fields, vals)]
    return out


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections the templates place right after chapter 1."""
    t = TXT[lang]
    punct = "：" if lang == "zh" else ":"
    zh = lang == "zh"
    cat = DIM_CATEGORIES[lang]
    entries = all_findings(data)
    tools = derive_tools(data)

    ohdr = (["问题编号", "类别", "问题名称", "攻击目标", "检测工具", "检测结果", "严重程度", "复现入口"] if zh else
            ["Finding ID", "Category", "Finding Name", "Attack Objective", "Detection Tool",
             "Detection Result", "Severity", "Reproduction Entry"])
    out = [f"## {t['overview']}", "", "| " + " | ".join(ohdr) + " |", ALIGN_OVERVIEW]
    for kind, f in entries:
        vals = [f.get("id"), cat[kind], f.get("name"), f.get("game"),
                ", ".join(finding_tool_names(f, kind, data, lang)),
                obj(f.get("repro")).get("actual"), severity(f.get("severity"), lang),
                obj(f.get("repro")).get("source", {}).get("path")]
        out.append("| " + " | ".join(cell(v, lang) for v in vals) + " |")

    thdr = (["工具名称", "工具版本", "工具类别", "检测问题数量", "对应问题编号", "总体结果"] if zh else
            ["Tool Name", "Tool Version", "Tool Category", "Findings Detected",
             "Corresponding Finding IDs", "Overall Result"])
    out += ["", f"## {t['tools_sum']}", "", "| " + " | ".join(thdr) + " |", ALIGN_TOOLS]
    km = KIND_ANALYSIS[lang]
    for tool in tools:
        vals = [tool["name"], tool["version"],
                ", ".join(km[k] for k in sorted(tool["kinds"])) or "—",
                len(tool["issues"]), ", ".join(sorted(tool["issues"])) or "—",
                "; ".join(sorted(tool["results"])) or "—"]
        out.append("| " + " | ".join(cell(v, lang) for v in vals) + " |")

    a = obj(data.get("algorithm"))
    head = f"{loc(a.get('name'), lang) or '—'}（{loc(a.get('route'), lang) or '—'}）" if zh else \
           f"{loc(a.get('name'), lang) or '—'} ({loc(a.get('route'), lang) or '—'})"
    out += ["", f"## {t['conclusion']}", "", f"**{head}**", ""]
    out.append(f"**{t['lbl_risk']}{punct}**")
    for kind in ("design", "proof", "code", "overall"):
        level = severity(overall_risk(data) if kind == "overall" else dimension_risk(data, kind), lang)
        out.append(f"- {DIM_RISK_NAMES[lang][kind]}{punct} `{level}`（{risk_line_basis(data, kind, lang)}）"
                   if zh else
                   f"- {DIM_RISK_NAMES[lang][kind]}{punct} `{level}` ({risk_line_basis(data, kind, lang)})")
    issues = entries[:5]
    out += ["", f"**{t['lbl_main_findings']}{punct}**", ""]
    out += [f"{i}. {loc(f.get('name'), lang) or f.get('id')}（{f.get('id')}）" if zh else
            f"{i}. {loc(f.get('name'), lang) or f.get('id')} ({f.get('id')})"
            for i, (_, f) in enumerate(issues, 1)] or ["1. —"]
    main_tools = [str(x["name"]) for x in tools[:5]]
    out += ["", f"**{t['lbl_main_tools']}{punct}**", ""]
    out += [f"{i}. {x}" for i, x in enumerate(main_tools, 1)] or ["1. —"]
    out += ["", f"**{t['lbl_summary']}{punct}**", "", quote(obj(data.get("notes")).get(lang), lang)]
    return out


def render(m, lang, case=None, *compat_args):
    # Keep compatibility with the previous public helper signature
    # render(manifest, lang, validation_errors, case).
    if compat_args:
        case = compat_args[-1]
    out = render_header_basic(m, lang)
    out += ["", "***", ""]
    out += render_summary_block(m, lang)
    for kind in ("design", "proof", "code"):
        out += ["", "***", ""] + render_section(m, kind, lang, case)
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--output-dir", type=Path)
    ap.add_argument("--force", action="store_true", help="replace existing report files")
    args = ap.parse_args()
    try:
        p = args.manifest.resolve(strict=True)
        m = read_manifest(p)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        ap.error(str(exc))
    case = p.parent
    out = (args.output_dir or case).resolve()
    try:
        out.relative_to(case)
    except ValueError:
        ap.error("output-dir must stay inside the case directory")
    a = m.get("algorithm", {})
    name = a.get("name", "") if isinstance(a, dict) else ""
    stem = safe_name(name) or "unidentified-pqke"
    outputs = {lang: out / f"{stem}_security_assessment_report_{lang}.md" for lang in ("zh", "en")}
    out.mkdir(parents=True, exist_ok=True)
    for file in outputs.values():
        if file.is_symlink():
            ap.error(f"report target must not be a symlink: {file}")
    for file in outputs.values():
        if file.exists() and not args.force:
            ap.error(f"report exists: {file}; pass --force to replace reports only")
    for lang, file in outputs.items():
        file.write_text(render(m, lang, case), encoding="utf-8")
        print(file)
    print("REPORTS RENDERED (STRUCTURE ONLY; NOT CRYPTOGRAPHIC CERTIFICATION)")


if __name__ == "__main__":
    main()
