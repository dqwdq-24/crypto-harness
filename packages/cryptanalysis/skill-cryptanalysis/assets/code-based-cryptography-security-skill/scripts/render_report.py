#!/usr/bin/env python3
"""Render assessment manifests into the flat report layout shared by
assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.
"""
import argparse
import json
from pathlib import Path

SEVERITIES_DESC = ["Severe", "High", "Medium", "Low"]
SEVERITY_ZH = {"Severe": "严重", "High": "高", "Medium": "中", "Low": "低", "PENDING": "暂不评级（评测未完成）"}
ALIGN_OVERVIEW = "| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |"
ALIGN_TOOLS = "| :--- | :--- | :--- | -----: | :----- | :--- |"
TXT = {
    "zh": {
        "title": "编码类密码算法安全评测报告",
        "intro": "本报告面向单个编码类后量子密码算法（签名 / KEM / KEX），按《公钥密码算法评估准则》逐项评测，优先评测目标密钥恢复、签名伪造 / IND-CCA2 / KEX 安全性、具体安全强度、形式化证明和代码安全。每个最终问题必须包含可执行复现代码、循环稳定性验证和可审计证据。",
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
        "repro": "复现代码与执行结果", "scope": "复现范围", "entry": "入口文件", "workdir": "工作目录", "prereq": "运行依赖", "command": "运行命令",
        "expected": "预期结果", "actual": "实际结果", "ran": "是否已执行", "exit": "退出码", "evidence": "证据文件", "limitations": "复现限制"
    },
    "en": {
        "title": "Code-Based Cryptography Algorithm Security Assessment Report",
        "intro": "This report assesses one code-based post-quantum cryptographic algorithm (signature / KEM / KEX) item by item against the Public-Key Security Evaluation Criteria, prioritizing target-key recovery, signature forgery / IND-CCA2 / KEX security, concrete security strength, formal proof, and code security. Every final finding must include executable reproduction code, repeated stability validation, and auditable evidence.",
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
        "repro": "Reproduction Code and Execution Result", "scope": "Reproduction Scope", "entry": "Entry File", "workdir": "Working Directory", "prereq": "Prerequisites", "command": "Command",
        "expected": "Expected Result", "actual": "Actual Result", "ran": "Executed", "exit": "Exit Code", "evidence": "Evidence Files", "limitations": "Limitations"
    }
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
    return SEVERITY_ZH.get(v, v) if lang == "zh" else v


def coverage_state(data, kind):
    return data.get("coverage", {}).get(kind, {}).get("state", "NOT_STARTED")


def empty_summary(data, kind, lang):
    return TXT[lang]["no_issue_complete"] if coverage_state(data, kind) == "COMPLETE" else TXT[lang]["no_issue_incomplete"]


def tools_text(f, lang):
    vals = [loc(t.get("name"), lang) for t in f.get("tools", []) if t.get("name")]
    return ", ".join(vals) or TXT[lang]["manual"]


def labels_meta_item(lang):
    return "Item" if lang == "en" else "项目"


def labels_meta_content(lang):
    return "Content" if lang == "en" else "内容"


def render_tools_table(f, lang):
    labels = {
        "zh": {"name":"工具名称","version":"工具版本","type":"分析类型","target":"检测对象","command":"执行命令","result":"工具结果","evidence_files":"证据文件"},
        "en": {"name":"Tool","version":"Version","type":"Analysis Type","target":"Target","command":"Command","result":"Tool Result","evidence_files":"Evidence Files"}
    }[lang]
    out = [f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|"]
    ts = f.get("tools", []) or [{}]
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
    r = f.get("reproduction") or {}
    out = [f"**{t['repro']}：**" if lang == "zh" else f"**{t['repro']}:**", ""]
    out += [f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|",
            f"| {t['scope']} | {cell(r.get('scope'), lang)} |",
            f"| {t['entry']} | {cell(r.get('entry_file'), lang)} |",
            f"| {t['workdir']} | {cell(r.get('working_directory'), lang)} |",
            f"| {t['prereq']} | {cell(r.get('prerequisites', []), lang)} |",
            f"| {t['ran']} | {cell(r.get('ran'), lang)} |",
            f"| {t['exit']} | {cell(r.get('exit_code'), lang)} |",
            f"| {t['evidence']} | {cell(r.get('evidence_files', []), lang)} |"]
    for item in r.get("files", []) or []:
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
    """Title, intro, status marker and the chapter-1 basic information table."""
    t = TXT[lang]
    a = data.get("algorithm", {})
    fields = ["算法编号","算法名称","算法类别（签名 / KEM / KEX）","数学基础","算法版本","参数集","代码版本","Commit ID","评测日期"] if lang == "zh" else ["Algorithm ID","Algorithm Name","Algorithm Category (Signature / KEM / KEX)","Mathematical Basis","Algorithm Version","Parameter Sets","Code Version","Commit ID","Assessment Date"]
    vals = [a.get("id"), a.get("name"), a.get("category"), a.get("math_basis"), a.get("version"), a.get("parameter_sets", []), a.get("code_version"), a.get("commit_id"), data.get("assessment_date")]
    out = [f"# {t['title']}", "", f"> {t['intro']}", "", t["status"], "", "***", "",
           f"# {t['basic']}", "",
           f"| {labels_meta_item(lang)} | {labels_meta_content(lang)} |", "|---|---|"]
    out += [f"| {k} | {cell(v, lang)} |" for k, v in zip(fields, vals)]
    return out


def render_stability(f, lang):
    st = f.get("stability") or {}
    cv = f.get("cross_validation") or {}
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
    rows = [
        (labels["mode"], st.get("mode")), (labels["status"], st.get("status")), (labels["required"], st.get("required_runs")),
        (labels["completed"], st.get("completed_runs")), (labels["seeds"], st.get("independent_seeds")),
        (labels["success"], f"{st.get('successes','')}/{st.get('failures','')}") , (labels["rate"], st.get("success_rate")),
        (labels["runtime"], runtime), (labels["seed_strategy"], st.get("seed_strategy")), (labels["criterion"], st.get("acceptance_criterion")),
        (labels["env"], st.get("environment_fingerprint")), (labels["evidence"], st.get("evidence_files", [])), (labels["summary"], st.get("summary"))
    ]
    out += [f"| {cell(k,lang)} | {cell(v,lang)} |" for k,v in rows]
    records = st.get("run_records") or []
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
        "zh": {"name":"问题名称","objective":"攻击目标","type":"问题类型","description":"问题描述","relation":"涉及编码关系/安全假设","tools":"检测工具","result":"检测结论","complexity":"攻击复杂度","impact":"安全影响","severity":"严重程度","fix":"修复建议","location":"问题位置","property":"安全性质","affects":"是否影响原安全结论","code":"问题代码"},
        "en": {"name":"Finding Name","objective":"Attack Objective","type":"Finding Type","description":"Description","relation":"Code Relation / Assumption","tools":"Tools","result":"Detection Conclusion","complexity":"Attack Complexity","impact":"Security Impact","severity":"Severity","fix":"Remediation","location":"Location","property":"Security Property","affects":"Affects Original Conclusion","code":"Affected Code"}
    }[lang]
    out = [f"### {f.get('id','')}", "", f"**{labels['name']}{punct}**", "", quote(f.get("name"), lang), "",
           f"**{labels['objective']}{punct}** `{f.get('attack_objective','')}`", "",
           f"**{labels['type']}{punct}** {cell(f.get('problem_type'), lang)}", "",
           f"**{labels['description']}{punct}**", "", quote(f.get("description"), lang)]
    if f.get("code_relation") or f.get("assumption"):
        out += ["", f"**{labels['relation']}{punct}**", "", quote(f.get("code_relation") or f.get("assumption"), lang)]
    if kind == "proof":
        out += ["", f"**{labels['property']}{punct}** {cell(f.get('security_property'), lang)}",
                "", f"**{labels['affects']}{punct}** {cell(f.get('affects_original_conclusion'), lang)}"]
    if kind == "code":
        lc = f.get("location", {})
        out += ["", f"**{labels['location']}{punct}**", "", f"| {'文件' if lang=='zh' else 'File'} | {'函数' if lang=='zh' else 'Function'} | {'行号' if lang=='zh' else 'Lines'} |", "|---|---|---|",
                f"| {cell(lc.get('file'),lang)} | {cell(lc.get('function'),lang)} | {cell(str(lc.get('start_line','')) + ('-' + str(lc.get('end_line')) if lc.get('end_line') else ''),lang)} |"]
        if f.get("code_snippet"):
            out += ["", f"**{labels['code']}{punct}**", ""] + code_block(loc(f.get("code_snippet"), lang), "c")
    out += ["", f"**{labels['tools']}{punct}**", ""] + render_tools_table(f, lang)
    out += ["", f"**{labels['result']}{punct}**", "", quote(f.get("detection_result"), lang)]
    ac = f.get("attack_complexity") or {}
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


def render_section(data, kind, lang):
    """One findings chapter: '# N. title' + '## detailed records' only (the
    global finding-overview table replaces the per-chapter summary tables)."""
    t = TXT[lang]
    fs = data.get("findings", {}).get(kind, [])
    out = [f"# {t[kind]}", "", f"## {t[kind + '_det']}", ""]
    if not fs:
        out += [empty_summary(data, kind, lang), ""]
        return out
    for i, f in enumerate(fs):
        if i:
            out += ["***", ""]
        out += render_finding_detail(f, kind, lang)
    return out


def highest(fs):
    for sev in SEVERITIES_DESC:
        if any(f.get("severity") == sev for f in fs):
            return sev
    return "" if not fs else ""


def derive_tools(data):
    agg = {}
    for kind in ("design", "proof", "code"):
        for f in data.get("findings", {}).get(kind, []):
            for tool in f.get("tools", []):
                name = loc(tool.get("name"), "en") or str(tool.get("tool_id", ""))
                if not name:
                    continue
                key = (name, loc(tool.get("version"), "en"))
                rec = agg.setdefault(key, {"name": tool.get("name") or tool.get("tool_id"), "version": tool.get("version"), "kinds": set(), "issues": set(), "results": []})
                rec["kinds"].add(kind); rec["issues"].add(f.get("id", ""))
                if tool.get("result"):
                    rec["results"].append(tool.get("result"))
    for cap, caprec in (data.get("tool_execution", {}).get("capabilities", {}) or {}).items():
        for run in caprec.get("runs", []) or []:
            if not isinstance(run, dict) or run.get("ran") is not True:
                continue
            name = str(run.get("tool_id", ""))
            if not name:
                continue
            version = str(run.get("version", ""))
            key = (name, version)
            rec = agg.setdefault(key, {"name": name, "version": version, "kinds": set(), "issues": set(), "results": []})
            rec["kinds"].add({"formal_computational":"proof", "static_analysis":"code", "sanitizers":"code", "dynamic_analysis":"code", "fuzzing":"code"}.get(cap, "design"))
            rec["issues"].add("CAPABILITY:" + cap)
            if run.get("result"):
                rec["results"].append(run.get("result"))
    return list(agg.values())


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections the templates place right after chapter 1."""
    t = TXT[lang]
    punct = "：" if lang == "zh" else ":"
    fs = data.get("findings", {})
    ratings = data.get("ratings", {})
    dim = {"zh":{"design":"算法设计安全","proof":"形式化证明安全","code":"算法代码安全","overall":"综合风险"}, "en":{"design":"Algorithm Design","proof":"Formal Proof","code":"Implementation Code","overall":"Overall Risk"}}[lang]
    cat = {"zh":{"design":"设计安全","proof":"形式化证明","code":"代码实现"}, "en":{"design":"Design","proof":"Formal Proof","code":"Implementation"}}[lang]
    all_findings = [(k, f) for k in ("design", "proof", "code") for f in fs.get(k, [])]
    tools = derive_tools(data)

    ohdr = ["问题编号","类别","问题名称","攻击目标","检测工具","检测结果","严重程度","复现入口"] if lang == "zh" else ["Finding ID","Category","Finding Name","Attack Objective","Detection Tool","Detection Result","Severity","Reproduction Entry"]
    out = [f"## {t['overview']}", "", "| " + " | ".join(ohdr) + " |", ALIGN_OVERVIEW]
    for kind, f in all_findings:
        vals = [f.get("id"), cat[kind], f.get("name"), f.get("attack_objective"), tools_text(f,lang), f.get("detection_result"), severity(f.get("severity"),lang), (f.get("reproduction") or {}).get("entry_file")]
        out.append("| " + " | ".join(cell(v,lang) for v in vals) + " |")

    thdr = ["工具名称","工具版本","工具类别","检测问题数量","对应问题编号","总体结果"] if lang == "zh" else ["Tool Name","Tool Version","Tool Category","Findings Detected","Corresponding Finding IDs","Overall Result"]
    out += ["", f"## {t['tools_sum']}", "", "| " + " | ".join(thdr) + " |", ALIGN_TOOLS]
    km = {"zh":{"design":"设计分析","proof":"形式化证明","code":"代码分析"}, "en":{"design":"Design Analysis","proof":"Formal Verification","code":"Code Analysis"}}[lang]
    for tool in tools:
        vals = [tool["name"], tool["version"], ", ".join(km[k] for k in sorted(tool["kinds"])), len(tool["issues"]), ", ".join(sorted(tool["issues"])), "; ".join(loc(x,lang) for x in tool["results"][:3])]
        out.append("| " + " | ".join(cell(v,lang) for v in vals) + " |")

    a = data.get("algorithm", {}); c = data.get("conclusion", {})
    out += ["", f"## {t['conclusion']}", "", f"**{a.get('id','')} — {loc(a.get('name'), lang)}**", ""]
    out.append(f"**{t['lbl_risk']}{punct}**")
    for kind in ("design", "proof", "code", "overall"):
        level = severity(ratings.get(kind, {}).get("level", "PENDING"), lang)
        basis = loc(ratings.get(kind, {}).get("basis"), lang)
        line = f"- {dim[kind]}{punct} `{level}`"
        if basis:
            line += f"（{basis}）" if lang == "zh" else f" ({basis})"
        out.append(line)
    issues = c.get("main_issues") or [f.get("name") for _, f in all_findings[:5]]
    out += ["", f"**{t['lbl_main_findings']}{punct}**", ""] + ([f"{i}. {loc(x,lang)}" for i, x in enumerate(issues, 1)] if issues else ["1. —"])
    main_tools = c.get("main_tools") or [x.get("name") for x in tools[:5]]
    out += ["", f"**{t['lbl_main_tools']}{punct}**", ""] + ([f"{i}. {loc(x,lang)}" for i, x in enumerate(main_tools, 1)] if main_tools else ["1. —"])
    out += ["", f"**{t['lbl_summary']}{punct}**", "", quote(c.get("summary"), lang)]
    return out


def render(data, lang):
    out = render_header_basic(data, lang)
    out += ["", "***", ""]
    out += render_summary_block(data, lang)
    for kind in ("design", "proof", "code"):
        out += ["", "***", ""] + render_section(data, kind, lang)
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--lang", choices=["zh","en","both"], default="both")
    ap.add_argument("--output")
    ap.add_argument("--output-dir")
    args = ap.parse_args()
    manifest = Path(args.manifest).resolve(strict=True)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if args.lang in {"zh","en"}:
        text = render(data,args.lang)
        target = Path(args.output).resolve() if args.output else None
        if target is not None:
            try:
                target.relative_to(manifest.parent)
            except ValueError:
                ap.error("output must stay inside the case directory")
            if target.is_symlink():
                ap.error("output must not be a symlink")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text,encoding="utf-8")
        else:
            print(text,end="")
        return
    out_dir = Path(args.output_dir or manifest.parent).resolve()
    try:
        out_dir.relative_to(manifest.parent)
    except ValueError:
        ap.error("output-dir must stay inside the case directory")
    targets = [out_dir / "security_assessment_report_zh.md",
               out_dir / "security_assessment_report_en.md"]
    for target in targets:
        if target.is_symlink():
            ap.error(f"report target must not be a symlink: {target}")
    out_dir.mkdir(parents=True,exist_ok=True)
    targets[0].write_text(render(data,"zh"),encoding="utf-8")
    targets[1].write_text(render(data,"en"),encoding="utf-8")
    print(targets[0])
    print(targets[1])


if __name__ == "__main__":
    main()
