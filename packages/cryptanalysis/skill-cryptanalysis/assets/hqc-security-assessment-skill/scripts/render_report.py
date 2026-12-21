#!/usr/bin/env python3
"""Render HQC assessment manifests into the flat report layout shared by
assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.

The manifest input schema is unchanged; reports use the shared four-section layout:
findings stay a flat list keyed by DESIGN-*/PROOF-*/CODE-* ids, alongside
parameter_sets, campaigns, ratings, rating_basis, tool_execution runs,
proof/code declarations, sources and the conclusion string. Data from the
retired chapters is merged, not dropped:
  - 1.1 profile / 1.2 installation: hardness assumptions, IND-CCA notions,
    parameter/DFR targets, sources+hashes -> chapter-1 basic-information
    table; installation evidence and proof obligations -> conclusion block;
    capability runs -> tool usage summary rows (CAPABILITY:<cap> pseudo-ids);
  - 2.1/3.1/4.1 per-chapter summary tables -> the global finding overview
    placed right after chapter 1 (same 8 columns, no data loss);
  - chapter 5 ratings/basis/level thresholds and chapter 6 conclusion ->
    the "评估结论 / Assessment Conclusion" block (four risk lines with
    rationale, condensed level thresholds, main findings, main tools,
    conclusion quote). The per-severity count matrix of old 5.3 is
    derivable from the finding overview and is not repeated.
The status marker always prints the fixed template placeholder; this script
no longer imports or calls validate_manifest.
"""
import argparse
import json
from pathlib import Path

KINDS = ('design', 'proof', 'code')
SEVERITIES = ('Severe', 'High', 'Medium', 'Low')
ALIGN_OVERVIEW = '| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |'
ALIGN_TOOLS = '| :--- | :--- | :--- | -----: | :----- | :--- |'
CAP_KIND = {'external_isd_estimator': 'design', 'formal_computational': 'proof',
            'static_analysis': 'code', 'sanitizer': 'code',
            'dynamic_analysis': 'code', 'fuzzing': 'code'}
ZHRISK = {'Severe': '严重', 'High': '高', 'Medium': '中', 'Low': '低',
          'PENDING': '暂不评级（评测未完成）', 'NOT_APPLICABLE': '不适用'}
TXT = {
    'zh': {
        'title': 'HQC KEM 安全评测报告',
        'intro': '本报告面向确定版本及参数集的 HQC 码基后量子密钥封装机制，优先评测目标公钥的密钥恢复、IND-CCA 选择密文攻击与具体安全强度，并审查解码失败率（DFR）、形式化证明和代码安全。每个最终问题必须包含可执行复现代码、循环稳定性验证和可审计证据；缩减参数实验不得冒充完整参数攻击。',
        'status': '**{DRAFT / 待验证 | FINAL}**',
        'basic': '1. 算法基本信息',
        'overview': '问题总览', 'tools_sum': '工具使用汇总', 'conclusion': '评估结论',
        'design': '2. 算法设计安全问题及检测工具', 'design_det': '设计问题详细记录',
        'proof': '3. 形式化证明问题及检测工具', 'proof_det': '形式化证明问题详细记录',
        'code': '4. 算法代码安全问题及检测工具', 'code_det': '代码问题详细记录',
        'lbl_risk': '风险等级', 'lbl_main_findings': '主要问题', 'lbl_main_tools': '主要检测工具', 'lbl_summary': '评测结论',
        'lbl_obligations': '形式化证明义务及覆盖', 'lbl_install': '工具安装证据',
        'risk_note': '等级口径：严重=确认或有强证据表明完整参数下核心 KEM 安全目标失效；高=显著降低安全性或可能导致核心目标破坏；中=需修复或进一步验证的实质弱点；低=有限影响的加固/保证缺口；评测覆盖与质量门禁未完成时记「暂不评级（评测未完成）」；缩减实例、DFR 估计或证明缺口不能单独断言完整参数 IND-CCA 失效。',
        'tracks': {'KEY_RECOVERY': '密钥恢复 / 等价解封装能力', 'CIPHERTEXT_FORGERY': 'IND-CCA 密文攻击 / 隐式拒绝', 'SECURITY_STRENGTH': '具体安全强度'},
        'not_recorded': '未记录', 'manual': '人工分析/未运行工具',
        'no_issue_complete': '未发现影响该维度安全结论的问题', 'no_issue_incomplete': '评测未完成，不能据此认定无问题',
        'item': '项目', 'content': '内容',
        'repro': '复现代码与执行结果', 'scope': '复现范围', 'entry': '入口文件', 'workdir': '工作目录',
        'prereq': '运行依赖', 'ran': '是否已执行', 'exit': '退出码', 'evidence': '证据文件',
        'command': '运行命令', 'expected': '预期结果', 'actual': '实际结果', 'limitations': '复现限制',
        'file': '复现文件',
        'stab': '稳定性与循环复核', 'cv': '独立交叉验证'
    },
    'en': {
        'title': 'HQC KEM Security Assessment Report',
        'intro': 'This report assesses an identified version and parameter sets of the HQC code-based post-quantum key encapsulation mechanism, prioritizing target-key recovery, IND-CCA chosen-ciphertext attacks, and concrete security strength, alongside decoding failure rate (DFR), proof soundness, and implementation security. Every final finding must include executable reproduction code, repeated stability validation, and auditable evidence; reduced-instance tests must not be presented as full-parameter attacks.',
        'status': '**{DRAFT / PENDING VERIFICATION | FINAL}**',
        'basic': '1. Algorithm Basic Information',
        'overview': 'Finding Overview', 'tools_sum': 'Tool Usage Summary', 'conclusion': 'Assessment Conclusion',
        'design': '2. Algorithm Design Security Findings and Detection Tools', 'design_det': 'Detailed Design Finding Records',
        'proof': '3. Formal Proof Security Findings and Detection Tools', 'proof_det': 'Detailed Formal-Proof Finding Records',
        'code': '4. Algorithm Code Security Findings and Detection Tools', 'code_det': 'Detailed Code Finding Records',
        'lbl_risk': 'Risk Levels', 'lbl_main_findings': 'Main Findings', 'lbl_main_tools': 'Main Tools', 'lbl_summary': 'Assessment Conclusion',
        'lbl_obligations': 'Proof Obligations and Coverage', 'lbl_install': 'Tool Installation Evidence',
        'risk_note': 'Level thresholds: Severe = confirmed or strongly evidenced full-parameter failure of a core KEM security goal; High = materially reduces security or may enable a core break; Medium = substantive weakness needing remediation or further validation; Low = limited-impact assurance gap; use Pending (assessment incomplete) until coverage and quality gates finish; a reduced instance, DFR estimate, or proof gap alone does not establish a full-parameter IND-CCA break.',
        'tracks': {'KEY_RECOVERY': 'Key Recovery / Equivalent Decapsulation', 'CIPHERTEXT_FORGERY': 'IND-CCA Ciphertext Attacks / Implicit Rejection', 'SECURITY_STRENGTH': 'Concrete Security Strength'},
        'not_recorded': 'Not recorded', 'manual': 'Manual analysis / tool not executed',
        'no_issue_complete': 'No finding was identified that affects the security conclusion for this dimension.', 'no_issue_incomplete': 'Assessment is incomplete; absence of findings is not evidence of security.',
        'item': 'Item', 'content': 'Content',
        'repro': 'Reproduction Code and Execution Result', 'scope': 'Reproduction Scope', 'entry': 'Entry File', 'workdir': 'Working Directory',
        'prereq': 'Prerequisites', 'ran': 'Executed', 'exit': 'Exit Code', 'evidence': 'Evidence Files',
        'command': 'Command', 'expected': 'Expected Result', 'actual': 'Actual Result', 'limitations': 'Limitations',
        'file': 'Reproduction File',
        'stab': 'Stability and Repeated Validation', 'cv': 'Independent Cross-Validation'
    }
}


def text(value, lang):
    if isinstance(value, dict):
        if lang in value:
            return text(value[lang], lang)
        if 'en' in value:
            return text(value['en'], lang)
        if 'zh' in value:
            return text(value['zh'], lang)
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, list):
        return ', '.join(text(x, lang) for x in value)
    return '' if value is None else str(value)


def cell(value, lang):
    return text(value, lang).replace('|', '\\|').replace('\n', '<br>')


def quote(value, lang):
    s = text(value, lang).strip() or '—'
    return '\n'.join('> ' + line if line else '>' for line in s.splitlines())


def code_block(value, language=''):
    value = str(value or '')
    fence = '````' if '```' in value else '```'
    return [f'{fence}{language}', value.rstrip(), fence]


def risk(value, lang):
    if not value:
        return ''
    return ZHRISK.get(value, value) if lang == 'zh' else ('Pending (assessment incomplete)' if value == 'PENDING' else value)


def track_label(value, lang):
    return TXT[lang]['tracks'].get(value, value) if value else ''


def category(finding):
    return {'DESIGN': 'design', 'PROOF': 'proof', 'CODE': 'code'}.get(str(finding.get('id', '')).split('-')[0])


def findings(data, kind):
    return [f for f in data.get('findings', []) or [] if category(f) == kind]


def finding_tools(f):
    tools = f.get('tools') or []
    if isinstance(tools, dict):
        tools = [tools]
    if isinstance(tools, str):
        tools = [{'name': tools}]
    return [t if isinstance(t, dict) else {'name': str(t)} for t in tools if t]


def tools_text(f, lang):
    vals = [text(t.get('name'), lang) for t in finding_tools(f) if t.get('name')]
    return ', '.join(vals) or TXT[lang]['manual']


def render_tools_table(f, lang):
    labels = {
        'zh': {'name': '工具名称', 'version': '工具版本', 'type': '分析类型', 'target': '检测对象', 'command': '执行命令', 'result': '工具结果', 'evidence_files': '证据文件'},
        'en': {'name': 'Tool', 'version': 'Version', 'type': 'Analysis Type', 'target': 'Target', 'command': 'Command', 'result': 'Tool Result', 'evidence_files': 'Evidence Files'}
    }[lang]
    out = [f"| {TXT[lang]['item']} | {TXT[lang]['content']} |", '|---|---|']
    for i, tool in enumerate(finding_tools(f) or [{}], 1):
        prefix = '' if i == 1 else ('工具 %d - ' % i if lang == 'zh' else 'Tool %d - ' % i)
        for k in ('name', 'version', 'type', 'target', 'command', 'result', 'evidence_files'):
            val = tool.get(k)
            if k == 'name' and not val:
                val = TXT[lang]['manual']
            if val or k == 'name':
                out.append(f"| {prefix}{labels[k]} | {cell(val, lang)} |")
    return out


def reproduction(f, lang):
    t = TXT[lang]
    punct = '：' if lang == 'zh' else ':'
    r = f.get('reproduction') or {}
    out = [f"**{t['repro']}{punct}**", '',
           f"| {t['item']} | {t['content']} |", '|---|---|',
           f"| {t['scope']} | {cell(r.get('scope'), lang)} |",
           f"| {t['entry']} | {cell(r.get('entry_file'), lang)} |",
           f"| {t['workdir']} | {cell(r.get('working_directory'), lang)} |",
           f"| {t['prereq']} | {cell(r.get('prerequisites', []), lang)} |",
           f"| {t['ran']} | {cell(r.get('ran'), lang)} |",
           f"| {t['exit']} | {cell(r.get('exit_code'), lang)} |",
           f"| {t['evidence']} | {cell(r.get('evidence_files', []), lang)} |"]
    for item in r.get('files', []) or []:
        out += ['', f"**{t['file']}: `{item.get('path', '')}`**", '']
        out += code_block(item.get('content', ''), item.get('language', ''))
    out += ['', f"**{t['command']}{punct}**", ''] + code_block(r.get('command', ''), 'bash')
    out += ['', f"**{t['expected']}{punct}**", '', quote(r.get('expected_result'), lang),
            '', f"**{t['actual']}{punct}**", '', quote(r.get('actual_result'), lang)]
    if r.get('limitations'):
        out += ['', f"**{t['limitations']}{punct}**", '', quote(r.get('limitations'), lang)]
    return out


def stability(f, lang):
    st = f.get('stability') or {}
    cv = f.get('cross_validation') or {}
    records = st.get('run_records') or []
    L = {
        'zh': {'mode': '验证模式', 'status': '稳定性状态', 'required': '要求重复次数', 'completed': '完成次数',
               'seeds': '独立 Seed 数', 'success': '成功/失败', 'rate': '成功率', 'runtime': '运行时间统计 (s)',
               'strategy': 'Seed 策略', 'criterion': '接受标准', 'env': '环境指纹', 'evidence': '稳定性证据', 'summary': '稳定性结论',
               'rh': ['Run', 'Seed', '退出码', '成功', '耗时(s)', '输出 SHA-256', '证据'],
               'cvh': ['状态', '验证方法', '与主验证独立', '验证结果', '证据']},
        'en': {'mode': 'Validation Mode', 'status': 'Stability Status', 'required': 'Required Runs', 'completed': 'Completed Runs',
               'seeds': 'Independent Seeds', 'success': 'Success/Failure', 'rate': 'Success Rate', 'runtime': 'Runtime Statistics (s)',
               'strategy': 'Seed Strategy', 'criterion': 'Acceptance Criterion', 'env': 'Environment Fingerprint', 'evidence': 'Stability Evidence', 'summary': 'Stability Conclusion',
               'rh': ['Run', 'Seed', 'Exit Code', 'Success', 'Runtime(s)', 'Output SHA-256', 'Evidence'],
               'cvh': ['Status', 'Method', 'Independent from Primary', 'Result', 'Evidence']}
    }[lang]
    seeds = {r.get('seed') for r in records if r.get('seed') is not None}
    passes = sum(r.get('outcome') == 'PASS' for r in records)
    fails = len(records) - passes
    durations = [r.get('duration_seconds') for r in records if isinstance(r.get('duration_seconds'), (int, float))]
    if durations:
        mean = round(sum(durations) / len(durations), 3)
        runtime = f"mean={mean}, min={min(durations)}, max={max(durations)}"
    else:
        runtime = ', '.join(f"{k}={st.get(k, '')}" for k in ('mean_runtime_seconds', 'stddev_runtime_seconds', 'min_runtime_seconds', 'max_runtime_seconds'))
    rate = st.get('success_rate')
    if rate is None and records:
        rate = f"{round(100 * passes / len(records))}%"
    rows = [
        (L['mode'], st.get('kind') or st.get('mode')),
        (L['status'], st.get('status')),
        (L['required'], st.get('required_runs')),
        (L['completed'], len(records) if records else st.get('completed_runs')),
        (L['seeds'], len(seeds) if records else st.get('independent_seeds')),
        (L['success'], f"{passes}/{fails}" if records else f"{st.get('successes', '')}/{st.get('failures', '')}"),
        (L['rate'], rate),
        (L['runtime'], runtime),
        (L['strategy'], st.get('seed_strategy')),
        (L['criterion'], st.get('acceptance_criterion')),
        (L['env'], st.get('environment_fingerprint')),
        (L['evidence'], st.get('evidence_files', [])),
        (L['summary'], st.get('summary'))
    ]
    out = [f"**{TXT[lang]['stab']}:**", '', f"| {TXT[lang]['item']} | {TXT[lang]['content']} |", '|---|---|']
    out += [f"| {cell(k, lang)} | {cell(v, lang)} |" for k, v in rows]
    if records:
        out += ['', '| ' + ' | '.join(L['rh']) + ' |', '|' + '---|' * len(L['rh'])]
        for r in records:
            vals = [r.get('run_id'), r.get('seed'), r.get('exit_code'), r.get('outcome'),
                    r.get('duration_seconds'), r.get('output_sha256'), r.get('output_log')]
            out.append('| ' + ' | '.join(cell(v, lang) for v in vals) + ' |')
    if cv:
        out += ['', f"**{TXT[lang]['cv']}:**", '', '| ' + ' | '.join(L['cvh']) + ' |', '|' + '---|' * 5,
                '| ' + ' | '.join(cell(v, lang) for v in [cv.get('status'), cv.get('method'), cv.get('independent_from_primary'), cv.get('result'), cv.get('evidence_files')]) + ' |']
    return out


def finding_detail(f, kind, lang):
    punct = '：' if lang == 'zh' else ':'
    L = {
        'zh': {'name': '问题名称', 'objective': '攻击目标', 'type': '问题类型', 'description': '问题描述',
               'relation': '涉及码关系/安全假设', 'anchors': '来源位置', 'property': '安全性质',
               'affects': '是否影响原安全结论', 'location': '问题位置', 'code': '问题代码', 'tools': '检测工具',
               'result': '检测结论', 'complexity': '攻击复杂度', 'impact': '安全影响', 'severity': '严重程度', 'fix': '修复建议',
               'fh': ['文件', '函数', '行号'], 'ch': ['指标', '结果'],
               'ac': [('经典时间复杂度', 'classical_time'), ('经典空间复杂度', 'classical_space'),
                      ('量子时间复杂度', 'quantum_time'), ('量子空间复杂度', 'quantum_space')]},
        'en': {'name': 'Finding Name', 'objective': 'Attack Objective', 'type': 'Finding Type', 'description': 'Description',
               'relation': 'Code Relation / Assumption', 'anchors': 'Source Anchors', 'property': 'Security Property',
               'affects': 'Affects Original Conclusion', 'location': 'Location', 'code': 'Affected Code', 'tools': 'Tools',
               'result': 'Detection Conclusion', 'complexity': 'Attack Complexity', 'impact': 'Security Impact', 'severity': 'Severity', 'fix': 'Remediation',
               'fh': ['File', 'Function', 'Lines'], 'ch': ['Metric', 'Result'],
               'ac': [('Classical Time', 'classical_time'), ('Classical Space', 'classical_space'),
                      ('Quantum Time', 'quantum_time'), ('Quantum Space', 'quantum_space')]}
    }[lang]
    out = [f"### {f.get('id', '')}", '',
           f"**{L['name']}{punct}**", '', quote(f.get('name'), lang), '',
           f"**{L['objective']}{punct}** `{track_label(f.get('attack_objective', ''), lang)}`", '',
           f"**{L['type']}{punct}** {cell(f.get('problem_type'), lang)}", '',
           f"**{L['description']}{punct}**", '', quote(f.get('description'), lang)]
    if f.get('code_relation') or f.get('assumption'):
        out += ['', f"**{L['relation']}{punct}**", '', quote(f.get('code_relation') or f.get('assumption'), lang)]
    if f.get('source_anchors'):
        out += ['', f"**{L['anchors']}{punct}**", '', quote(f.get('source_anchors'), lang)]
    if kind == 'proof':
        out += ['', f"**{L['property']}{punct}** {cell(f.get('security_property'), lang)}",
                '', f"**{L['affects']}{punct}** {cell(f.get('affects_original_conclusion'), lang)}"]
    if kind == 'code':
        lc = f.get('location') or {}
        lines = str(lc.get('start_line', '')) + ('-' + str(lc.get('end_line')) if lc.get('end_line') else '')
        out += ['', f"**{L['location']}{punct}**", '',
                '| ' + ' | '.join(L['fh']) + ' |', '|' + '---|' * 3,
                f"| {cell(lc.get('file'), lang)} | {cell(lc.get('function'), lang)} | {cell(lines, lang)} |"]
        if f.get('code_snippet'):
            out += ['', f"**{L['code']}{punct}**", ''] + code_block(text(f.get('code_snippet'), lang), 'c')
    out += ['', f"**{L['tools']}{punct}**", ''] + render_tools_table(f, lang)
    out += ['', f"**{L['result']}{punct}**", '', quote(f.get('detection_result'), lang)]
    ac = f.get('attack_complexity') or {}
    if ac:
        out += ['', f"**{L['complexity']}{punct}**", '', '| ' + ' | '.join(L['ch']) + ' |', '|' + '---|' * 2]
        out += [f"| {cell(label, lang)} | {cell(ac.get(key), lang)} |" for label, key in L['ac']]
    out += ['', f"**{L['impact']}{punct}**", '', quote(f.get('security_impact'), lang),
            '', f"**{L['severity']}{punct}** `{risk(f.get('severity', 'PENDING'), lang)}`"]
    if f.get('fix_recommendation'):
        out += ['', f"**{L['fix']}{punct}**", '', quote(f.get('fix_recommendation'), lang)]
    out += [''] + reproduction(f, lang) + [''] + stability(f, lang) + ['']
    return out


def section(data, kind, lang):
    """One findings chapter: '# N. title' + '## detailed records' only (the
    global finding-overview table replaces the per-chapter summary tables)."""
    t = TXT[lang]
    fs = findings(data, kind)
    out = [f"# {t[kind]}", '', f"## {t[kind + '_det']}", '']
    if not fs:
        complete = data.get('assessment_state') == 'FINAL'
        out += [t['no_issue_complete'] if complete else t['no_issue_incomplete'], '']
        return out
    for i, f in enumerate(fs):
        if i:
            out += ['***', '']
        out += finding_detail(f, kind, lang)
    return out


def derive_tools(data):
    agg = {}
    for kind in KINDS:
        for f in findings(data, kind):
            for tool in finding_tools(f):
                name = text(tool.get('name'), 'en') or str(tool.get('tool_id', ''))
                if not name:
                    continue
                key = (name, text(tool.get('version'), 'en'))
                rec = agg.setdefault(key, {'name': tool.get('name') or tool.get('tool_id'), 'version': tool.get('version'),
                                           'kinds': set(), 'issues': set(), 'results': [], 'statuses': set()})
                rec['kinds'].add(kind)
                rec['issues'].add(str(f.get('id', '')))
                if tool.get('result'):
                    rec['results'].append(tool.get('result'))
    for run in data.get('tool_execution', []) or []:
        name = str(run.get('tool_name') or '—')
        key = (name, str(run.get('version') or ''))
        rec = agg.setdefault(key, {'name': name, 'version': run.get('version'),
                                   'kinds': set(), 'issues': set(), 'results': [], 'statuses': set()})
        rec['kinds'].add(CAP_KIND.get(run.get('capability'), 'design'))
        rec['issues'].add('CAPABILITY:' + str(run.get('capability', '')))
        if run.get('status'):
            rec['statuses'].add(str(run.get('status')))
        if run.get('result'):
            rec['results'].append(run.get('result'))
    return list(agg.values())


def render_header_basic(data, lang):
    """Title, intro, fixed status placeholder and the chapter-1 basic
    information table (9 rows, HQC/KEM domain labels)."""
    t = TXT[lang]
    a = data.get('algorithm', {}) or {}
    profile = a.get('hqc_profile', {}) or {}
    zh = lang == 'zh'
    fields = ('算法编号', '算法名称', '算法类别（IND-CCA 口径）', '数学基础（汉明拟循环码 / 困难假设）', '算法版本',
              '参数集（汉明拟循环参数 / DFR 目标）', '代码版本', 'Commit ID（来源与哈希）', '评测日期') if zh else (
             'Algorithm ID', 'Algorithm Name', 'Algorithm Category (IND-CCA Notion)',
             'Mathematical Basis (Hamming Quasi-Cyclic Code / Hardness Assumptions)', 'Algorithm Version',
             'Parameter Sets (Hamming Quasi-Cyclic Parameters / DFR Targets)', 'Code Version',
             'Commit ID (Sources and Hashes)', 'Assessment Date')
    cat_val = [v for v in (a.get('category'), a.get('security_notions') or profile.get('security_notions')) if v]
    math_val = [v for v in (a.get('math_basis'), a.get('assumptions') or profile.get('assumptions')) if v]
    commit_val = [v for v in (a.get('commit_id'), data.get('sources')) if v]
    values = (a.get('id'), a.get('name') or 'HQC', cat_val, math_val, a.get('version'),
              data.get('parameter_sets', []) or [], a.get('code_version'), commit_val, data.get('assessment_date'))
    out = [f"# {t['title']}", '', f"> {t['intro']}", '', t['status'], '', '***', '',
           f"# {t['basic']}", '', f"| {t['item']} | {t['content']} |", '|---|---|']
    out += [f"| {k} | {cell(v, lang)} |" for k, v in zip(fields, values)]
    return out


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections the templates place right after chapter 1."""
    t = TXT[lang]
    punct = '：' if lang == 'zh' else ':'
    ratings = data.get('ratings') or {}
    basis = data.get('rating_basis') or {}
    dim = {'zh': {'design': '算法设计安全', 'proof': '形式化证明安全', 'code': '算法代码安全', 'overall': '综合风险'},
           'en': {'design': 'Algorithm Design', 'proof': 'Formal Proof', 'code': 'Implementation Code', 'overall': 'Overall Risk'}}[lang]
    cat = {'zh': {'design': '设计安全', 'proof': '形式化证明', 'code': '代码实现'},
           'en': {'design': 'Design', 'proof': 'Formal Proof', 'code': 'Implementation'}}[lang]
    km = {'zh': {'design': '设计分析', 'proof': '形式化证明', 'code': '代码分析'},
          'en': {'design': 'Design Analysis', 'proof': 'Formal Verification', 'code': 'Code Analysis'}}[lang]
    all_findings = [f for k in KINDS for f in findings(data, k)]
    tools = derive_tools(data)

    ohdr = ['问题编号', '类别', '问题名称', '攻击目标', '检测工具', '检测结果', '严重程度', '复现入口'] if lang == 'zh' else [
        'Finding ID', 'Category', 'Finding Name', 'Attack Objective', 'Detection Tool', 'Detection Result', 'Severity', 'Reproduction Entry']
    out = [f"## {t['overview']}", '', '| ' + ' | '.join(ohdr) + ' |', ALIGN_OVERVIEW]
    for f in all_findings:
        vals = [f.get('id'), cat.get(category(f) or '', ''), f.get('name'),
                track_label(f.get('attack_objective', ''), lang), tools_text(f, lang), f.get('detection_result'),
                risk(f.get('severity', 'PENDING'), lang), (f.get('reproduction') or {}).get('entry_file')]
        out.append('| ' + ' | '.join(cell(v, lang) for v in vals) + ' |')

    thdr = ['工具名称', '工具版本', '工具类别', '检测问题数量', '对应问题编号', '总体结果'] if lang == 'zh' else [
        'Tool Name', 'Tool Version', 'Tool Category', 'Findings Detected', 'Corresponding Finding IDs', 'Overall Result']
    out += ['', f"## {t['tools_sum']}", '', '| ' + ' | '.join(thdr) + ' |', ALIGN_TOOLS]
    for tool in tools:
        overall = '; '.join(sorted(tool['statuses']) + [text(r, lang) for r in tool['results'][:3]])
        vals = [tool['name'], tool['version'], ', '.join(km[k] for k in sorted(tool['kinds'])),
                len(tool['issues']), ', '.join(sorted(tool['issues'])), overall]
        out.append('| ' + ' | '.join(cell(v, lang) for v in vals) + ' |')

    a = data.get('algorithm', {}) or {}
    out += ['', f"## {t['conclusion']}", '', f"**{a.get('id', '')} — {a.get('name') or 'HQC'}**", '']
    out.append(f"**{t['lbl_risk']}{punct}**")
    for kind in (*KINDS, 'overall'):
        level = risk(ratings.get(kind, 'PENDING'), lang)
        line = f"- {dim[kind]}{punct} `{level}`"
        b = basis.get(kind)
        if b:
            line += f"（{text(b, lang)}）" if lang == 'zh' else f" ({text(b, lang)})"
        out.append(line)
    out += ['', f"> {t['risk_note']}"]
    proof = data.get('proof') or {}
    if proof:
        claimed = proof.get('claimed')
        mark = ('已声明' if claimed else '未声明') if lang == 'zh' else ('claimed' if claimed else 'not claimed')
        tail = f"（{mark}）" if lang == 'zh' else f" ({mark})"
        out += ['', f"**{t['lbl_obligations']}{punct}** {cell(proof.get('obligations'), lang)}{tail}"]
    if data.get('tool_installation_evidence'):
        out += ['', f"**{t['lbl_install']}{punct}** {cell(data.get('tool_installation_evidence'), lang)}"]
    issues = [text(f.get('name'), lang) for f in all_findings]
    out += ['', f"**{t['lbl_main_findings']}{punct}**", '']
    out += [f"{i}. {x}" for i, x in enumerate(issues, 1)] or ['1. —']
    main_tools = [text(tool['name'], lang) for tool in tools]
    out += ['', f"**{t['lbl_main_tools']}{punct}**", '']
    out += [f"{i}. {x}" for i, x in enumerate(main_tools, 1)] or ['1. —']
    out += ['', f"**{t['lbl_summary']}{punct}**", '', quote(data.get('conclusion'), lang)]
    return out


def render(data, lang):
    out = render_header_basic(data, lang)
    out += ['', '***', '']
    out += render_summary_block(data, lang)
    for kind in KINDS:
        out += ['', '***', ''] + section(data, kind, lang)
    return '\n'.join(out).rstrip() + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest')
    ap.add_argument('--lang', choices=('zh', 'en', 'both'), default='both')
    ap.add_argument('--output-dir')
    ap.add_argument('--force', action='store_true', help='replace existing report files')
    args = ap.parse_args()
    path = Path(args.manifest).resolve(strict=True)
    data = json.loads(path.read_text(encoding='utf-8'))
    case = path.parent
    out = Path(args.output_dir).resolve() if args.output_dir else case
    try:
        out.relative_to(case)
    except ValueError:
        ap.error('output-dir must stay inside the case directory')
    langs = ('zh', 'en') if args.lang == 'both' else (args.lang,)
    targets = [out / f'security_assessment_report_{lang}.md' for lang in langs]
    out.mkdir(parents=True, exist_ok=True)
    for target in targets:
        if target.is_symlink():
            ap.error(f'report target must not be a symlink: {target}')
        if target.exists() and not args.force:
            ap.error(f'report exists: {target}; pass --force to replace it')
    for lang, target in zip(langs, targets):
        target.write_text(render(data, lang), encoding='utf-8')
        print(target)


if __name__ == '__main__':
    main()
