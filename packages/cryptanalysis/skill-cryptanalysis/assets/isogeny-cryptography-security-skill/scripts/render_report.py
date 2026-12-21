#!/usr/bin/env python3
"""Render isogeny assessment manifests into the flat report layout shared by
assets/report-template-zh.md and assets/report-template-en.md:
  name-bearing header/status -> 1. basic info -> finding overview / tool usage
  summary / assessment conclusion -> 2. design findings -> 3. formal-proof
  findings -> 4. code findings.
The manifest schema is unchanged. Isogeny domain content (construction-family
branching, torsion/GPST attack paths, signature-forgery paths, concrete
strength estimates, implementation side channels) is carried inside the
per-finding detail records, the stability run-record tables, and the
independent cross-validation tables. The status marker is a fixed template
placeholder; validate_manifest is no longer invoked at render time (only a
local safety check rejects unsafe reproduction paths).
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from init_assessment import TRACKS

SEVERITIES_DESC = ["Severe", "High", "Medium", "Low"]
SEVERITY_ZH = {"Severe": "严重", "High": "高", "Medium": "中", "Low": "低",
               "PENDING": "暂不评级（评测未完成）", "NOT_APPLICABLE": "不适用（不在评测范围）"}
SEVERITY_EN = {"PENDING": "Pending (assessment incomplete)", "NOT_APPLICABLE": "N/A (not in scope)"}
ALIGN_OVERVIEW = "| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |"
ALIGN_TOOLS = "| :--- | :--- | :--- | -----: | :----- | :--- |"
PREFIXES = ("DESIGN", "PROOF", "CODE")
KIND_OF = {"DESIGN": "design", "PROOF": "proof", "CODE": "code"}
CAP_KIND = {"formal_computational": "proof", "static_analysis": "code", "sanitizer": "code",
            "sanitizers": "code", "dynamic_analysis": "code", "fuzzing": "code",
            "external_isogeny_attack_estimator": "design", "self_authored_attack_estimator": "design"}
TXT = {
    "zh": {
        "intro": "本报告面向单个基于椭圆曲线同源的后量子密码算法（KEM / PKE / 签名），按构造分流（SIDH/SIKE、CSIDH、SQIsign 等）优先评测密钥恢复、密文攻击或签名伪造、具体安全强度、形式化证明和代码安全。报告事实来自单一评测清单，未完成的评测显式标注 DRAFT；每个最终问题必须包含可执行复现代码、循环稳定性验证和可审计证据。",
        "status": "**{DRAFT / 待验证 | FINAL}**",
        "basic": "1. 算法基本信息",
        "overview": "问题总览",
        "tools_sum": "工具使用汇总",
        "conclusion": "评估结论",
        "design": "2. 算法设计安全问题及检测工具", "design_det": "设计问题详细记录",
        "proof": "3. 形式化证明问题及检测工具", "proof_det": "形式化证明问题详细记录",
        "code": "4. 算法代码安全问题及检测工具", "code_det": "代码问题详细记录",
        "lbl_risk": "风险等级", "lbl_main_findings": "主要问题", "lbl_main_tools": "主要检测工具", "lbl_summary": "评测结论",
        "pending": "暂不评级（评测未完成）", "not_recorded": "未记录", "manual": "人工分析/未运行工具",
        "no_issue_complete": "未发现影响该维度安全结论的问题", "no_issue_incomplete": "评测未完成，不能据此认定无问题",
        "basis_na": "该维度不在本次评测范围内",
        "basis_complete": "该维度覆盖已完成；基于已确认问题及其稳定性与独立交叉验证证据评级",
        "basis_pending": "评测未完成，暂缓评级",
        "basis_provisional": "评测未完成；评级为临时结论，以最终复核为准",
        "repro": "复现代码与执行结果", "scope": "复现范围", "entry": "入口文件", "workdir": "工作目录", "prereq": "运行依赖", "command": "运行命令",
        "expected": "预期结果", "actual": "实际结果", "ran": "是否已执行", "exit": "退出码", "evidence": "证据文件", "limitations": "复现限制"
    },
    "en": {
        "intro": "This report assesses one isogeny-based post-quantum cryptographic algorithm (KEM / PKE / signature), branching by construction family (SIDH/SIKE, CSIDH, SQIsign, etc.) and prioritizing key recovery, ciphertext attacks or signature forgery, concrete security strength, formal proof, and code security. All report facts come from a single manifest; incomplete assessments are clearly marked DRAFT. Every final finding must include executable reproduction code, repeated stability validation, and auditable evidence.",
        "status": "**{DRAFT / PENDING VERIFICATION | FINAL}**",
        "basic": "1. Algorithm Basic Information",
        "overview": "Finding Overview",
        "tools_sum": "Tool Usage Summary",
        "conclusion": "Assessment Conclusion",
        "design": "2. Algorithm Design Security Findings and Detection Tools", "design_det": "Detailed Design Finding Records",
        "proof": "3. Formal Proof Security Findings and Detection Tools", "proof_det": "Detailed Formal-Proof Finding Records",
        "code": "4. Algorithm Code Security Findings and Detection Tools", "code_det": "Detailed Code Finding Records",
        "lbl_risk": "Risk Levels", "lbl_main_findings": "Main Findings", "lbl_main_tools": "Main Tools", "lbl_summary": "Assessment Conclusion",
        "pending": "Pending (assessment incomplete)", "not_recorded": "Not recorded", "manual": "Manual analysis / tool not executed",
        "no_issue_complete": "No finding was identified that affects the security conclusion for this dimension.", "no_issue_incomplete": "Assessment is incomplete; absence of findings is not evidence of security.",
        "basis_na": "Dimension is outside the scope of this assessment",
        "basis_complete": "Coverage complete; rated from confirmed findings with stability and independent cross-validation evidence",
        "basis_pending": "Assessment incomplete; rating deferred",
        "basis_provisional": "Assessment incomplete; rating is provisional pending final review",
        "repro": "Reproduction Code and Execution Result", "scope": "Reproduction Scope", "entry": "Entry File", "workdir": "Working Directory", "prereq": "Prerequisites", "command": "Command",
        "expected": "Expected Result", "actual": "Actual Result", "ran": "Executed", "exit": "Exit Code", "evidence": "Evidence Files", "limitations": "Limitations"
    }
}


def slug_for(name):
    """Keep Unicode algorithm names, prohibit traversal and disambiguate collisions."""
    normalized = unicodedata.normalize('NFKC', name)
    safe = re.sub(r'[^\w-]+', '-', normalized, flags=re.UNICODE).strip('-_')[:64].strip('-_')
    if not safe or safe in ('.', '..'):
        safe = 'algorithm'
    return f'{safe}-{hashlib.sha256(name.encode("utf-8")).hexdigest()[:10]}'


def as_dict(value):
    return value if isinstance(value, dict) else {}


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
    if lang == "zh":
        return SEVERITY_ZH.get(v, v)
    return SEVERITY_EN.get(v, v)


def coverage_state(data, kind):
    state = as_dict(data.get("coverage")).get(kind, "NOT_STARTED")
    if isinstance(state, dict):
        state = state.get("state", "NOT_STARTED")
    return state or "NOT_STARTED"


def empty_summary(data, kind, lang):
    return TXT[lang]["no_issue_complete"] if coverage_state(data, kind) == "COMPLETE" else TXT[lang]["no_issue_incomplete"]


def findings_for(data, prefix):
    return [f for f in data.get("findings", []) or []
            if isinstance(f, dict) and str(f.get("id", "")).startswith(prefix + "-")]


def tools_text(f, lang):
    vals = [loc(t.get("name"), lang) for t in as_dict_list(f.get("tools")) if t.get("name")]
    return ", ".join(vals) or TXT[lang]["manual"]


def as_dict_list(value):
    return [x for x in (value or []) if isinstance(x, dict)]


def labels_meta_item(lang):
    return "Item" if lang == "en" else "项目"


def labels_meta_content(lang):
    return "Content" if lang == "en" else "内容"


def category_value(algorithm, lang):
    """Construction-family routing: category with its priority evaluation tracks."""
    cat = str(as_dict(algorithm).get("category", "") or "")
    tracks = TRACKS.get(cat) or ()
    if not tracks:
        return as_dict(algorithm).get("category")
    joined = " / ".join(tracks)
    return f"{cat}（评测轨道：{joined}）" if lang == "zh" else f"{cat} (tracks: {joined})"


def render_tools_table(f, lang):
    labels = {
        "zh": {"name":"工具名称","version":"工具版本","type":"分析类型","target":"检测对象","command":"执行命令","result":"工具结果","evidence_files":"证据文件"},
        "en": {"name":"Tool","version":"Version","type":"Analysis Type","target":"Target","command":"Command","result":"Tool Result","evidence_files":"Evidence Files"}
    }[lang]
    out = [f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|"]
    ts = as_dict_list(f.get("tools")) or [{}]
    for i, tool in enumerate(ts, 1):
        prefix = "" if i == 1 else ((f"工具 {i} - " if lang == "zh" else f"Tool {i} - "))
        for k in ("name", "version", "type", "target", "command", "result", "evidence_files"):
            val = tool.get(k)
            if k == "name" and not val:
                val = TXT[lang]["manual"]
            if val or k == "name":
                out.append(f"| {prefix}{labels[k]} | {cell(val, lang)} |")
    return out


def render_reproduction(f, lang):
    t = TXT[lang]
    r = as_dict(f.get("reproduction"))
    out = [f"**{t['repro']}：**" if lang == "zh" else f"**{t['repro']}:**", ""]
    out += [f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|",
            f"| {t['scope']} | {cell(r.get('scope'), lang)} |",
            f"| {t['entry']} | {cell(r.get('entry_file'), lang)} |",
            f"| {t['workdir']} | {cell(r.get('working_directory'), lang)} |",
            f"| {t['prereq']} | {cell(r.get('prerequisites', []), lang)} |",
            f"| {t['ran']} | {cell(r.get('ran'), lang)} |",
            f"| {t['exit']} | {cell(r.get('exit_code'), lang)} |",
            f"| {t['evidence']} | {cell(r.get('evidence_files', []), lang)} |"]
    for item in as_dict_list(r.get("files")):
        title = ("复现文件" if lang == "zh" else "Reproduction File") + f": `{item.get('path','')}`"
        out += ["", f"**{title}**", ""]
        out += code_block(item.get("content", ""), item.get("language", ""))
    out += ["", f"**{t['command']}：**" if lang == "zh" else f"**{t['command']}:**", ""]
    out += code_block(r.get("command", ""), "bash")
    out += ["", f"**{t['expected']}：**" if lang == "zh" else f"**{t['expected']}:**", "", quote(r.get("expected_result"), lang),
            "", f"**{t['actual']}：**" if lang == "zh" else f"**{t['actual']}:**", "", quote(r.get("actual_result"), lang)]
    if r.get("limitations"):
        out += ["", f"**{t['limitations']}：**" if lang == "zh" else f"**{t['limitations']}:**", "", quote(r.get("limitations"), lang)]
    return out


def render_header_basic(data, lang):
    """Name-bearing title, intro quote, fixed status marker and the chapter-1
    basic information table (9 rows, isogeny-flavored labels)."""
    t = TXT[lang]
    a = as_dict(data.get("algorithm"))
    name = loc(a.get("name"), lang) or ""
    title = f"{name} 安全评估报告" if lang == "zh" else f"{name} Security Assessment Report"
    if lang == "zh":
        fields = ["算法编号", "算法名称", "算法类别", "构造分流", "数学基础", "算法版本",
                  "参数集（曲线/超奇异参数）", "代码来源与哈希", "评测日期"]
    else:
        fields = ["Algorithm ID", "Algorithm Name", "Algorithm Category", "Isogeny Family",
                  "Mathematical Basis", "Algorithm Version",
                  "Parameter Sets (Curve / Supersingular Parameters)", "Code Sources & Hashes", "Assessment Date"]
    src_vals = []
    for s in data.get("sources", []) or []:
        if isinstance(s, dict):
            src_vals.append(f"{s.get('path', '')} (sha256: {s.get('sha256', '')})")
        else:
            src_vals.append(str(s))
    param_vals = []
    for ps in data.get("parameter_sets", []) or []:
        if isinstance(ps, dict):
            label = str(ps.get("name", ""))
            extra = {k: v for k, v in ps.items() if k != "name"}
            if extra:
                label += f" ({json.dumps(extra, ensure_ascii=False, sort_keys=True)})"
            param_vals.append(label)
        else:
            param_vals.append(str(ps))
    vals = [a.get("id"), a.get("name"), category_value(a, lang), a.get("family"),
            a.get("math_basis"), a.get("version"), param_vals, src_vals, data.get("assessment_date")]
    out = [f"# {title}", "", f"> {t['intro']}", "", t["status"], "", "***", "",
           f"# {t['basic']}", "",
           f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|"]
    out += [f"| {k} | {cell(v, lang)} |" for k, v in zip(fields, vals)]
    return out


def render_stability(f, lang):
    st = as_dict(f.get("stability"))
    cv = as_dict(f.get("cross_validation"))
    if lang == "zh":
        title = "稳定性与循环复核"
        labels = {
            "mode":"验证模式", "status":"稳定性状态", "required":"要求重复次数", "completed":"完成次数",
            "seeds":"独立 Seed 数", "success":"成功/失败", "rate":"成功率", "runtime":"运行时间统计 (s)",
            "seed_strategy":"Seed 策略", "criterion":"接受标准", "env":"环境指纹", "evidence":"稳定性证据", "summary":"稳定性结论"
        }
        run_hdr = ["Run", "Seed", "退出码", "成功", "耗时(s)", "stdout SHA-256", "stderr SHA-256", "证据"]
        cv_title = "独立交叉验证"
        cv_labels = ["状态", "验证方法", "与主验证独立", "验证结果", "证据"]
    else:
        title = "Stability and Repeated Validation"
        labels = {
            "mode":"Validation Mode", "status":"Stability Status", "required":"Required Runs", "completed":"Completed Runs",
            "seeds":"Independent Seeds", "success":"Success/Failure", "rate":"Success Rate", "runtime":"Runtime Statistics (s)",
            "seed_strategy":"Seed Strategy", "criterion":"Acceptance Criterion", "env":"Environment Fingerprint", "evidence":"Stability Evidence", "summary":"Stability Conclusion"
        }
        run_hdr = ["Run", "Seed", "Exit Code", "Success", "Runtime(s)", "stdout SHA-256", "stderr SHA-256", "Evidence"]
        cv_title = "Independent Cross-Validation"
        cv_labels = ["Status", "Method", "Independent from Primary", "Result", "Evidence"]
    out = [f"**{title}:**", "", f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|"]
    runtime = ", ".join([
        f"mean={st.get('mean_runtime_seconds','')}", f"std={st.get('stddev_runtime_seconds','')}",
        f"min={st.get('min_runtime_seconds','')}", f"max={st.get('max_runtime_seconds','')}"
    ])
    completed = st.get("completed_runs", st.get("runs"))
    rows = [
        (labels["mode"], st.get("mode")), (labels["status"], st.get("status")), (labels["required"], st.get("required_runs")),
        (labels["completed"], completed), (labels["seeds"], st.get("independent_seeds")),
        (labels["success"], f"{st.get('successes','')}/{st.get('failures','')}") , (labels["rate"], st.get("success_rate")),
        (labels["runtime"], runtime), (labels["seed_strategy"], st.get("seed_strategy")), (labels["criterion"], st.get("acceptance_criterion")),
        (labels["env"], st.get("environment_fingerprint")), (labels["evidence"], st.get("evidence_files", [])), (labels["summary"], st.get("summary"))
    ]
    out += [f"| {cell(k,lang)} | {cell(v,lang)} |" for k,v in rows]
    records = as_dict_list(st.get("run_records"))
    if records:
        out += ["", f"| " + " | ".join(run_hdr) + " |", "|" + "---|" * len(run_hdr)]
        for rec in records:
            vals = [rec.get("run_id"), rec.get("seed"), rec.get("exit_code"), rec.get("success"), rec.get("runtime_seconds"), rec.get("stdout_sha256"), rec.get("stderr_sha256"), rec.get("evidence_files", [])]
            out.append("| " + " | ".join(cell(v,lang) for v in vals) + " |")
    if cv:
        out += ["", f"**{cv_title}:**", "", f"| {cv_labels[0]} | {cv_labels[1]} | {cv_labels[2]} | {cv_labels[3]} | {cv_labels[4]} |", "|---|---|---|---|---|",
                "| " + " | ".join(cell(v,lang) for v in [cv.get("status"), cv.get("method"), cv.get("independent_from_primary"), cv.get("result"), cv.get("evidence_files", [])]) + " |"]
    return out


def render_finding_detail(f, kind, lang):
    punct = "：" if lang == "zh" else ":"
    labels = {
        "zh": {"name":"问题名称","objective":"攻击目标","type":"问题类型","description":"问题描述","relation":"涉及同源关系/安全假设","anchors":"源码锚点","tools":"检测工具","result":"检测结论","complexity":"攻击复杂度","impact":"安全影响","severity":"严重程度","fix":"修复建议","location":"问题位置","property":"安全性质","affects":"是否影响原安全结论","code":"问题代码"},
        "en": {"name":"Finding Name","objective":"Attack Objective","type":"Finding Type","description":"Description","relation":"Isogeny Relation / Assumption","anchors":"Source Anchors","tools":"Tools","result":"Detection Conclusion","complexity":"Attack Complexity","impact":"Security Impact","severity":"Severity","fix":"Remediation","location":"Location","property":"Security Property","affects":"Affects Original Conclusion","code":"Affected Code"}
    }[lang]
    out = [f"### {f.get('id','')}", "", f"**{labels['name']}{punct}**", "", quote(f.get("name"), lang), ""]
    if f.get("attack_objective"):
        out += [f"**{labels['objective']}{punct}** `{loc(f.get('attack_objective'), lang)}`", ""]
    if f.get("problem_type"):
        out += [f"**{labels['type']}{punct}** {cell(f.get('problem_type'), lang)}", ""]
    out += [f"**{labels['description']}{punct}**", "", quote(f.get("description"), lang)]
    if f.get("isogeny_relation") or f.get("assumption"):
        out += ["", f"**{labels['relation']}{punct}**", "", quote(f.get("isogeny_relation") or f.get("assumption"), lang)]
    if f.get("source_anchors"):
        out += ["", f"**{labels['anchors']}{punct}**", "", quote(f.get("source_anchors"), lang)]
    if kind == "proof":
        if f.get("security_property"):
            out += ["", f"**{labels['property']}{punct}** {cell(f.get('security_property'), lang)}"]
        if f.get("affects_original_conclusion"):
            out += ["", f"**{labels['affects']}{punct}** {cell(f.get('affects_original_conclusion'), lang)}"]
    if kind == "code":
        lc = as_dict(f.get("location"))
        lines_txt = str(lc.get("start_line", "")) + (("-" + str(lc.get("end_line"))) if lc.get("end_line") else "")
        out += ["", f"**{labels['location']}{punct}**", "",
                f"| {'文件' if lang=='zh' else 'File'} | {'函数' if lang=='zh' else 'Function'} | {'行号' if lang=='zh' else 'Lines'} |", "|---|---|---|",
                f"| {cell(lc.get('file'),lang)} | {cell(lc.get('function'),lang)} | {cell(lines_txt,lang)} |"]
        if f.get("code_snippet"):
            out += ["", f"**{labels['code']}{punct}**", ""] + code_block(loc(f.get("code_snippet"), lang), "c")
    out += ["", f"**{labels['tools']}{punct}**", ""] + render_tools_table(f, lang)
    out += ["", f"**{labels['result']}{punct}**", "", quote(f.get("detection_result"), lang)]
    ac = as_dict(f.get("attack_complexity"))
    if ac:
        hdr = ["指标", "结果"] if lang == "zh" else ["Metric", "Result"]
        rows = [("经典时间复杂度" if lang=='zh' else "Classical Time", ac.get("classical_time")), ("经典空间复杂度" if lang=='zh' else "Classical Space", ac.get("classical_space")), ("量子时间复杂度" if lang=='zh' else "Quantum Time", ac.get("quantum_time")), ("量子空间复杂度" if lang=='zh' else "Quantum Space", ac.get("quantum_space"))]
        out += ["", f"**{labels['complexity']}{punct}**", "", "| " + " | ".join(hdr) + " |", "|---|---|"] + [f"| {k} | {cell(v,lang)} |" for k,v in rows]
    out += ["", f"**{labels['impact']}{punct}**", "", quote(f.get("security_impact"), lang),
            "", f"**{labels['severity']}{punct}** `{severity(f.get('severity'), lang)}`"]
    if f.get("fix_recommendation"):
        out += ["", f"**{labels['fix']}{punct}**", "", quote(f.get("fix_recommendation"), lang)]
    out += [""] + render_reproduction(f, lang) + [""] + render_stability(f, lang) + [""]
    return out


def render_section(data, prefix, lang):
    """One findings chapter: '# N. title' + '## detailed records' only (the
    global finding-overview table replaces the per-chapter summary tables)."""
    t = TXT[lang]
    kind = KIND_OF[prefix]
    fs = findings_for(data, prefix)
    out = [f"# {t[kind]}", "", f"## {t[kind + '_det']}", ""]
    if not fs:
        out += [empty_summary(data, kind, lang), ""]
        return out
    for i, f in enumerate(fs):
        if i:
            out += ["***", ""]
        out += render_finding_detail(f, kind, lang)
    return out


def derive_tools(data):
    """Aggregate per-finding tools plus the top-level tool_execution records
    (isogeny schema: a list of {capability, status, command, version, ...})."""
    agg = {}

    def rec_for(name, version):
        return agg.setdefault((name, version), {"name": name, "version": version, "kinds": set(), "issues": set(), "results": []})

    for prefix in PREFIXES:
        kind = KIND_OF[prefix]
        for f in findings_for(data, prefix):
            for tool in as_dict_list(f.get("tools")):
                name = loc(tool.get("name"), "en") or str(tool.get("tool_id", ""))
                if not name:
                    continue
                rec = rec_for(tool.get("name") or tool.get("tool_id"), tool.get("version"))
                rec["kinds"].add(kind)
                rec["issues"].add(f.get("id", ""))
                if tool.get("result"):
                    rec["results"].append(tool.get("result"))
    for run in as_dict_list(data.get("tool_execution")):
        name = str(run.get("tool_id") or run.get("tool") or run.get("name") or run.get("capability") or "")
        if not name:
            continue
        capability = str(run.get("capability", "") or "")
        rec = rec_for(name, str(run.get("version", "")))
        rec["kinds"].add(CAP_KIND.get(capability, "design"))
        rec["issues"].add("CAPABILITY:" + (capability or "unknown"))
        outcome = run.get("result") or run.get("status")
        if outcome:
            rec["results"].append(outcome)
    return [rec for rec in agg.values() if rec["kinds"]]


def rating_parts(data, kind, lang):
    """Return (level, basis). The isogeny schema stores flat rating strings, so
    the judgment basis is derived from scope/coverage state; a dict-shaped
    rating with an explicit basis is honored verbatim when present."""
    t = TXT[lang]
    raw = as_dict(data.get("ratings")).get(kind)
    if isinstance(raw, dict):
        return raw.get("level", "PENDING"), loc(raw.get("basis"), lang)
    level = raw if isinstance(raw, str) and raw else "PENDING"
    if level == "NOT_APPLICABLE" or (as_dict(data.get("scope")).get(kind, True) is False and kind != "overall"):
        return level, t["basis_na"]
    if coverage_state(data, kind) == "COMPLETE":
        return level, t["basis_complete"]
    if level == "PENDING":
        return level, t["basis_pending"]
    return level, t["basis_provisional"]


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections the templates place right after chapter 1."""
    t = TXT[lang]
    punct = "：" if lang == "zh" else ":"
    ratings = as_dict(data.get("ratings"))
    dim = {"zh":{"design":"算法设计安全","proof":"形式化证明安全","code":"算法代码安全","overall":"综合风险"}, "en":{"design":"Algorithm Design","proof":"Formal Proof","code":"Implementation Code","overall":"Overall Risk"}}[lang]
    cat = {"zh":{"design":"设计安全","proof":"形式化证明","code":"代码实现"}, "en":{"design":"Design","proof":"Formal Proof","code":"Implementation"}}[lang]
    km = {"zh":{"design":"设计分析","proof":"形式化证明","code":"代码分析"}, "en":{"design":"Design Analysis","proof":"Formal Verification","code":"Code Analysis"}}[lang]
    all_findings = [(KIND_OF[p], f) for p in PREFIXES for f in findings_for(data, p)]
    tools = derive_tools(data)

    ohdr = ["问题编号","类别","问题名称","攻击目标","检测工具","检测结果","严重程度","复现入口"] if lang == "zh" else ["Finding ID","Category","Finding Name","Attack Objective","Detection Tool","Detection Result","Severity","Reproduction Entry"]
    out = [f"## {t['overview']}", "", "| " + " | ".join(ohdr) + " |", ALIGN_OVERVIEW]
    for kind, f in all_findings:
        vals = [f.get("id"), cat[kind], f.get("name"), f.get("attack_objective"), tools_text(f, lang), f.get("detection_result"), severity(f.get("severity"), lang), as_dict(f.get("reproduction")).get("entry_file")]
        out.append("| " + " | ".join(cell(v,lang) for v in vals) + " |")

    thdr = ["工具名称","工具版本","工具类别","检测问题数量","对应问题编号","总体结果"] if lang == "zh" else ["Tool Name","Tool Version","Tool Category","Findings Detected","Corresponding Finding IDs","Overall Result"]
    out += ["", f"## {t['tools_sum']}", "", "| " + " | ".join(thdr) + " |", ALIGN_TOOLS]
    for tool in tools:
        vals = [tool["name"], tool["version"], ", ".join(km[k] for k in sorted(tool["kinds"])), len(tool["issues"]), ", ".join(sorted(tool["issues"])), "; ".join(loc(x,lang) for x in tool["results"][:3])]
        out.append("| " + " | ".join(cell(v,lang) for v in vals) + " |")

    a = as_dict(data.get("algorithm")); c = as_dict(data.get("conclusion"))
    ident = str(a.get("id", "") or "")
    head = f"{ident} — {loc(a.get('name'), lang)}" if ident else loc(a.get('name'), lang)
    out += ["", f"## {t['conclusion']}", "", f"**{head}**", ""]
    out.append(f"**{t['lbl_risk']}{punct}**")
    for kind in ("design", "proof", "code", "overall"):
        level, basis = rating_parts(data, kind, lang)
        line = f"- {dim[kind]}{punct} `{severity(level, lang)}`"
        if basis:
            line += f"（{basis}）" if lang == "zh" else f" ({basis})"
        out.append(line)
    issues = c.get("main_issues") or [loc(f.get("name"), lang) for _, f in all_findings[:5]]
    out += ["", f"**{t['lbl_main_findings']}{punct}**", ""] + ([f"{i}. {loc(x,lang)}" for i, x in enumerate(issues, 1)] if issues else ["1. —"])
    main_tools = c.get("main_tools") or [x["name"] for x in tools[:5]]
    out += ["", f"**{t['lbl_main_tools']}{punct}**", ""] + ([f"{i}. {loc(x,lang)}" for i, x in enumerate(main_tools, 1)] if main_tools else ["1. —"])
    if "summary" in c:
        summary_value = c.get("summary")
    elif "zh" in c or "en" in c:
        summary_value = c
    else:
        summary_value = None
    out += ["", f"**{t['lbl_summary']}{punct}**", "", quote(summary_value, lang)]
    return out


def render(data, lang):
    out = render_header_basic(data, lang)
    out += ["", "***", ""]
    out += render_summary_block(data, lang)
    for prefix in PREFIXES:
        out += ["", "***", ""] + render_section(data, prefix, lang)
    return "\n".join(out).rstrip() + "\n"


def unsafe_reproduction(data):
    """Local safety gate (replaces the old validate_manifest call in main):
    reproduction sources must be case-relative, non-traversal paths."""
    for f in data.get("findings", []) or []:
        if not isinstance(f, dict):
            continue
        for item in as_dict(f.get("reproduction")).get("files", []) or []:
            path = item.get("path", "") if isinstance(item, dict) else ""
            if not isinstance(path, str) or not path or Path(path).is_absolute() or ".." in Path(path).parts:
                return f"{f.get('id', '')}: unsafe or empty reproduction source path"
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--lang", choices=("zh", "en", "both"), default="both")
    p.add_argument("--output-dir", type=Path)
    a = p.parse_args()
    data = json.loads(a.manifest.read_text(encoding="utf-8"))
    bad = unsafe_reproduction(data)
    if bad:
        p.error(bad)
    case = a.manifest.resolve().parent
    output = (a.output_dir or case).resolve()
    try:
        output.relative_to(case)
    except ValueError:
        p.error("reports must stay inside the case directory")
    output.mkdir(parents=True, exist_ok=True)
    name = str(as_dict(data.get("algorithm")).get("name") or "algorithm")
    langs = ("zh", "en") if a.lang == "both" else (a.lang,)
    targets = [output / f"{slug_for(name)}_security_assessment_report_{lang}.md" for lang in langs]
    for target in targets:
        if target.is_symlink():
            p.error("report output cannot be a symlink")
    for lang, target in zip(langs, targets):
        target.write_text(render(data, lang), encoding="utf-8")
        print(target)


if __name__ == "__main__":
    main()
