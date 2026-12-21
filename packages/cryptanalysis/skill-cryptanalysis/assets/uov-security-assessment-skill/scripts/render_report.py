#!/usr/bin/env python3
"""Render UOV assessment manifests into the flat report layout shared by
assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool summary / conclusion
  -> 2. design findings -> 3. formal-proof findings -> 4. code findings.

The manifest schema is unchanged; the UOV-specific derivations are preserved
(tool aggregation over finding tools and case-level executions, risk ordering,
run_records and independent cross-validation tables). The status marker is the
fixed template placeholder; validate_manifest.py is no longer invoked.
"""
import argparse
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

LEVELS = ('Severe', 'High', 'Medium', 'Low')
LEVEL_ZH = {'Severe': '严重', 'High': '高', 'Medium': '中', 'Low': '低',
            'PENDING': '暂不评级（评测未完成）', 'NOT_APPLICABLE': '不适用'}
KINDS = ('DESIGN', 'PROOF', 'CODE')
TRACKS = ('KEY_FORGERY', 'SIGNATURE_FORGERY', 'SECURITY_STRENGTH')
TRACK_NAMES = {
    'KEY_FORGERY': ('密钥伪造', 'Key Forgery'),
    'SIGNATURE_FORGERY': ('签名伪造', 'Signature Forgery'),
    'SECURITY_STRENGTH': ('具体安全强度', 'Concrete Strength'),
}
ALIGN_OVERVIEW = '| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |'
ALIGN_TOOLS = '| :--- | :--- | :--- | -----: | :----- | :--- |'

TXT = {
    'zh': {
        'title': 'UOV 算法安全评测报告',
        'intro': ('本报告面向单个 UOV 多变量后量子密码算法，采用 UOV 专属攻击模型优先评测密钥伪造/等价私钥/密钥恢复、'
                  '签名伪造与具体安全强度；每个最终问题必须包含可执行复现代码、循环稳定性验证和可审计证据；'
                  '工具以真实执行记录为准，仅安装状态不构成方案特定检测结果；报告不构成密码学认证。'),
        'status': '**{DRAFT / 待验证 | FINAL}**',
        'basic': '1. 算法基本信息',
        'overview': '问题总览', 'tools_sum': '工具使用汇总', 'conclusion': '评估结论',
        'design': '2. 算法设计安全问题及检测工具', 'design_det': '设计问题详细记录',
        'proof': '3. 形式化证明问题及检测工具', 'proof_det': '形式化证明问题详细记录',
        'code': '4. 算法代码安全问题及检测工具', 'code_det': '代码问题详细记录',
        'lbl_risk': '风险等级', 'lbl_main_findings': '主要问题', 'lbl_main_tools': '主要检测工具', 'lbl_summary': '评测结论',
        'dim': {'DESIGN': '算法设计安全', 'PROOF': '形式化证明安全', 'CODE': '算法代码安全', 'overall': '综合风险'},
        'cat': {'DESIGN': '设计安全', 'PROOF': '形式化证明', 'CODE': '代码实现'},
        'km': {'DESIGN': '设计分析', 'PROOF': '形式化证明', 'CODE': '代码分析'},
        'manual': '人工分析/未运行工具',
        'no_issue_scope': '不在评估范围内',
        'no_issue_complete': '未登记发现；完整覆盖不等于已证明安全',
        'no_issue_incomplete': '评测未完成，不能据此认定无问题',
        'runs_note': '执行 {n} 条运行记录',
        'field': '域 q', 'vinegar': '醋变量 v', 'oil': '油变量 o', 'ext': '扩域', 'source': '来源',
        'ratio': 'v/o', 'classical': '经典', 'quantum': '量子',
        'tracks_label': '攻击路径', 'families_label': '攻击族',
        'applicable': ('适用', '不适用', '未判定/未测试'),
        'needs_evidence': '（须来源及证据）',
    },
    'en': {
        'title': 'UOV Algorithm Security Assessment Report',
        'intro': ('This report assesses one UOV multivariate post-quantum cryptographic algorithm, prioritizing key '
                  'forgery/equivalent-key/key recovery, signature forgery, and concrete security strength under '
                  'UOV-specific attack models; every final finding must include executable reproduction code, repeated '
                  'stability validation, and auditable evidence; tools count only through actual execution records and '
                  'installation status alone does not establish scheme-specific results; it is not cryptographic certification.'),
        'status': '**{DRAFT / PENDING VERIFICATION | FINAL}**',
        'basic': '1. Algorithm Basic Information',
        'overview': 'Finding Overview', 'tools_sum': 'Tool Usage Summary', 'conclusion': 'Assessment Conclusion',
        'design': '2. Algorithm Design Security Findings and Detection Tools', 'design_det': 'Detailed Design Finding Records',
        'proof': '3. Formal Proof Security Findings and Detection Tools', 'proof_det': 'Detailed Formal-Proof Finding Records',
        'code': '4. Algorithm Code Security Findings and Detection Tools', 'code_det': 'Detailed Code Finding Records',
        'lbl_risk': 'Risk Levels', 'lbl_main_findings': 'Main Findings', 'lbl_main_tools': 'Main Tools', 'lbl_summary': 'Assessment Conclusion',
        'dim': {'DESIGN': 'Algorithm Design', 'PROOF': 'Formal Proof', 'CODE': 'Implementation Code', 'overall': 'Overall Risk'},
        'cat': {'DESIGN': 'Design', 'PROOF': 'Formal Proof', 'CODE': 'Implementation'},
        'km': {'DESIGN': 'Design Analysis', 'PROOF': 'Formal Verification', 'CODE': 'Code Analysis'},
        'manual': 'Manual analysis / tool not executed',
        'no_issue_scope': 'outside assessment scope',
        'no_issue_complete': 'No finding recorded; complete coverage does not prove security.',
        'no_issue_incomplete': 'Assessment is incomplete; absence of findings is not evidence of security.',
        'runs_note': '{n} run record(s) executed',
        'field': 'Field q', 'vinegar': 'Vinegar v', 'oil': 'Oil o', 'ext': 'Extension', 'source': 'Source',
        'ratio': 'oil/vinegar', 'classical': 'Classical', 'quantum': 'Quantum',
        'tracks_label': 'attack tracks', 'families_label': 'attack families',
        'applicable': ('applicable', 'not applicable', 'unknown / not tested'),
        'needs_evidence': ' (source/evidence required)',
    },
}


def obj(value):
    return value if isinstance(value, dict) else {}


def seq(value):
    return value if isinstance(value, list) else []


def loc(value, lang):
    if value is None:
        return ''
    if isinstance(value, dict):
        if lang in value:
            return str(value[lang])
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, list):
        return ', '.join(loc(v, lang) for v in value)
    return str(value)


def cell(value, lang):
    return loc(value, lang).replace('|', '\\|').replace('\n', '<br>')


def quote(value, lang):
    return '\n'.join('> ' + part if part else '>' for part in (loc(value, lang).strip() or '—').splitlines())


def fence(content, language=''):
    source = str(content or '')
    width = max(3, max((len(m) for m in re.findall(r'`+', source)), default=0) + 1)
    marker = '`' * width
    return [marker + str(language), source.rstrip(), marker]


def severity(value, lang):
    return LEVEL_ZH.get(value, value or 'PENDING') if lang == 'zh' else value or 'PENDING'


def anchor(value):
    a = obj(value)
    return ' / '.join(str(a[k]) for k in ('source_file', 'locator', 'claim') if a.get(k)) or '—'


def grouped(data):
    groups = {kind: [] for kind in KINDS}
    for finding in seq(data.get('findings')):
        if isinstance(finding, dict) and finding.get('category') in groups:
            groups[finding['category']].append(finding)
    return groups


def highest(findings):
    return next((level for level in LEVELS if any(f.get('severity') == level for f in findings)), '')


def record_rows(runs):
    return [[r.get('run_id'), r.get('seed'), r.get('exit_code'), r.get('duration_seconds'),
             r.get('outcome'), r.get('output_sha256'), r.get('output_log')]
            for r in runs if isinstance(r, dict)]


# ---------------------------------------------------------------- chapter 1

def param_structures(params, lang):
    """Per-parameter-set UOV structure (field q, vinegar v, oil o, extension,
    source anchors) folded into the chapter-1 basic information table."""
    t = TXT[lang]
    zh = lang == 'zh'
    segs = []
    for p in params:
        part = f"{p.get('id')}: {t['field']}={p.get('field_q')}, {t['vinegar']}={p.get('v')}, {t['oil']}={p.get('o')}"
        ext = obj(p.get('extension_field')).get('definition')
        if ext:
            part += (f"（{t['ext']} {loc(ext, lang)}）" if zh else f" ({t['ext']} {loc(ext, lang)})")
        src = ', '.join(anchor(x) for x in seq(p.get('data_sources')))
        if src != '—':
            part += (f"；{t['source']} {src}" if zh else f"; {t['source']} {src}")
        segs.append(part)
    return segs


def strength_segments(params, lang):
    """Oil/vinegar ratio, concrete strength estimates, priority attack-track
    states and attack-family applicability, folded into chapter 1."""
    t = TXT[lang]
    zh = lang == 'zh'
    segs = []
    for p in params:
        strength = obj(p.get('security_strength'))
        parts = []
        v, o = p.get('v'), p.get('o')
        if isinstance(v, (int, float)) and isinstance(o, (int, float)) and o:
            parts.append(f"{t['ratio']}={v}/{o}={round(v / o, 2)}")
        bits = []
        for mode, label in (('classical', t['classical']), ('quantum', t['quantum'])):
            estimate = obj(strength.get(mode)).get('estimate_bits')
            if estimate is not None:
                bits.append(f"{label} {estimate} bit")
        if bits:
            parts.append(' / '.join(bits))
        states = []
        for track in TRACKS:
            rec = next((x for x in seq(p.get('priority_tracks'))
                        if isinstance(x, dict) and x.get('track') == track), {})
            states.append(f"{TRACK_NAMES[track][0 if zh else 1]}={rec.get('status') or 'PENDING'}")
        parts.append((t['tracks_label'] + ': ' if zh else t['tracks_label'] + ': ') + '/'.join(states))
        for attack in seq(strength.get('attacks')):
            if not isinstance(attack, dict):
                continue
            applicable = attack.get('applicable')
            state = t['applicable'][0] if applicable is True else t['applicable'][1] if applicable is False else t['applicable'][2]
            text = f"{attack.get('name')}={state}"
            if applicable is False:
                evidence = ', '.join(str(x) for x in seq(attack.get('exclusion_evidence'))) or anchor(attack.get('source_anchor'))
                if evidence != '—':
                    text += f"（{evidence}）" if zh else f" ({evidence})"
                else:
                    text += t['needs_evidence']
            parts.append(text)
        if parts:
            segs.append(f"{p.get('id')}：" if zh else f"{p.get('id')}: ")
            segs[-1] += '；'.join(str(x) for x in parts) if zh else '; '.join(str(x) for x in parts)
    return segs


def basic_fields(data, lang):
    """The 9-row basic information table; row labels are UOV-adjusted but the
    table stays isomorphic to the lattice reference (no 1.x subsections)."""
    zh = lang == 'zh'
    a = obj(data.get('algorithm'))
    params = [p for p in seq(data.get('parameter_sets')) if isinstance(p, dict)]
    structure = '；'.join(param_structures(params, lang)) or '—'
    strength = '；'.join(strength_segments(params, lang)) or '—'
    code_line = ' / '.join(str(x) for x in (a.get('code_version'), a.get('commit_id')) if x) or '—'
    return [
        ('算法编号' if zh else 'Algorithm ID', a.get('id')),
        ('算法名称' if zh else 'Algorithm Name', a.get('name')),
        ('算法类别' if zh else 'Algorithm Category', a.get('family')),
        ('数学基础' if zh else 'Mathematical Basis',
         'UOV / 多变量二次方程' if zh else 'UOV / Multivariate Quadratic Equations'),
        ('UOV 版本' if zh else 'UOV Version', a.get('version')),
        ('参数集（域 q / 醋变量 v / 油变量 o）' if zh else 'Parameter Sets (Field q / Vinegar v / Oil o)', structure),
        ('油醋变量比例与安全强度' if zh else 'Oil-Vinegar Ratio and Security Strength', strength),
        ('代码版本 / Commit ID' if zh else 'Code Version / Commit ID', code_line),
        ('评测日期' if zh else 'Assessment Date', data.get('assessment_date')),
    ]


def render_header_basic(data, lang):
    """Title, intro, fixed status marker and the chapter-1 table."""
    t = TXT[lang]
    zh = lang == 'zh'
    out = [f"# {t['title']}", '', '> ' + t['intro'], '', t['status'], '', '***', '',
           f"# {t['basic']}", '',
           f"| {'项目' if zh else 'Item'} | {'内容' if zh else 'Content'} |", '|---|---|']
    out += [f"| {label} | {cell(value, lang)} |" for label, value in basic_fields(data, lang)]
    return out


# ------------------------------------------------- global summary sections

def finding_tools_cell(f, lang):
    names = [loc(x.get('name'), lang) for x in seq(f.get('tools'))
             if isinstance(x, dict) and x.get('name')]
    return ', '.join(names) or TXT[lang]['manual']


def derive_tools(data):
    """Aggregate finding-level tools plus case-level executions (strength
    external tools, proof obligations, build/KAT, static, sanitizers, dynamic,
    fuzzing) into the 6-column tool usage summary."""
    agg = {}

    def record_for(name, version):
        key = (str(name), str(version or ''))
        return agg.setdefault(key, {'name': name, 'version': version, 'kinds': set(),
                                    'issues': set(), 'results': [], 'runs': 0})

    def valid_runs(records):
        return [r for r in seq(records) if isinstance(r, dict)]

    for kind in KINDS:
        for f in grouped(data)[kind]:
            for tool in seq(f.get('tools')):
                if not isinstance(tool, dict):
                    continue
                name = tool.get('name') or tool.get('tool_id')
                if not name:
                    continue
                rec = record_for(name, tool.get('version'))
                rec['kinds'].add(kind)
                rec['issues'].add(str(f.get('id', '')))
                if tool.get('result'):
                    rec['results'].append(tool.get('result'))
    for tool in [t for p in seq(data.get('parameter_sets')) if isinstance(p, dict)
                 for t in seq(obj(obj(p).get('security_strength')).get('external_tools'))
                 if isinstance(t, dict) and t.get('name')]:
        rec = record_for(tool.get('name'), tool.get('version'))
        rec['kinds'].add('DESIGN')
        rec['issues'].add('CAPABILITY:security_strength')
        rec['runs'] += len(valid_runs(tool.get('run_records')))
        if tool.get('output_log'):
            rec['results'].append(tool.get('output_log'))
    for obligation in seq(obj(data.get('proof')).get('obligations')):
        if not isinstance(obligation, dict) or not obligation.get('method'):
            continue
        rec = record_for(obligation.get('method'), '')
        rec['kinds'].add('PROOF')
        rec['issues'].add('CAPABILITY:proof_obligation')
        rec['runs'] += len(valid_runs(obligation.get('execution_records')))
        if obligation.get('evidence'):
            rec['results'].append(obligation.get('evidence'))
    for capability in ('build_kat', 'static', 'sanitizer', 'dynamic', 'fuzzing'):
        entries = obj(data.get('code')).get(capability)
        entries = entries if isinstance(entries, list) else [entries]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            rec = record_for(entry.get('tool') or entry.get('name') or capability, entry.get('version'))
            rec['kinds'].add('CODE')
            rec['issues'].add('CAPABILITY:' + capability)
            rec['runs'] += len(valid_runs(entry.get('run_records')))
            if entry.get('evidence'):
                rec['results'].append(entry.get('evidence'))
    return list(agg.values())


def dimension_basis(data, kind, groups, lang):
    """Per-dimension basis: scope, finding count, highest severity and the
    severity breakdown (folds the old chapter-5 statistics)."""
    zh = lang == 'zh'
    if kind == 'overall':
        findings = [f for k in KINDS for f in groups[k]]
        scope = None
    else:
        findings = groups[kind]
        scope = obj(data.get('scope')).get(kind.lower())
    if scope is False:
        return TXT[lang]['no_issue_scope']
    if findings:
        breakdown = '/'.join(f"{severity(level, lang)}{sum(f.get('severity') == level for f in findings)}"
                             for level in LEVELS)
        if zh:
            return f"{len(findings)} 项问题，最高 {severity(highest(findings), lang)}；{breakdown}"
        return f"{len(findings)} finding(s), highest {severity(highest(findings), lang)}; {breakdown}"
    return TXT[lang]['no_issue_complete'] if scope is True else TXT[lang]['no_issue_incomplete']


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections placed right after chapter 1."""
    t = TXT[lang]
    zh = lang == 'zh'
    punct = '：' if zh else ':'
    groups = grouped(data)
    all_findings = [(kind, f) for kind in KINDS for f in groups[kind]]
    ratings = obj(data.get('ratings'))
    tools = derive_tools(data)

    ohdr = ['问题编号', '类别', '问题名称', '攻击目标', '检测工具', '检测结果', '严重程度', '复现入口'] if zh else [
        'Finding ID', 'Category', 'Finding Name', 'Attack Objective', 'Detection Tool', 'Detection Result',
        'Severity', 'Reproduction Entry']
    out = ['## ' + t['overview'], '', '| ' + ' | '.join(ohdr) + ' |', ALIGN_OVERVIEW]
    for kind, f in all_findings:
        vals = [f.get('id'), t['cat'][kind], f.get('title'), f.get('attack_objective'),
                finding_tools_cell(f, lang), f.get('detection_result'), severity(f.get('severity'), lang),
                obj(f.get('reproduction')).get('entry_file')]
        out.append('| ' + ' | '.join(cell(v, lang) for v in vals) + ' |')

    thdr = ['工具名称', '工具版本', '工具类别', '检测问题数量', '对应问题编号', '总体结果'] if zh else [
        'Tool Name', 'Tool Version', 'Tool Category', 'Findings Detected', 'Corresponding Finding IDs',
        'Overall Result']
    out += ['', '## ' + t['tools_sum'], '', '| ' + ' | '.join(thdr) + ' |', ALIGN_TOOLS]
    for tool in tools:
        overall = '; '.join(loc(x, lang) for x in tool['results'][:3])
        if tool['runs']:
            note = TXT[lang]['runs_note'].format(n=tool['runs'])
            overall = (overall + ('；' if zh else '; ') + note) if overall else note
        vals = [tool['name'], tool['version'] or '—',
                ', '.join(t['km'][k] for k in sorted(tool['kinds'])), len(tool['issues']),
                ', '.join(sorted(tool['issues'])), overall or '—']
        out.append('| ' + ' | '.join(cell(v, lang) for v in vals) + ' |')

    a = obj(data.get('algorithm'))
    out += ['', '## ' + t['conclusion'], '', f"**{a.get('id', '')} — {loc(a.get('name'), lang)}**", '']
    out.append('**' + t['lbl_risk'] + punct + '**')
    for kind in ('DESIGN', 'PROOF', 'CODE', 'overall'):
        level = severity(ratings.get('overall' if kind == 'overall' else kind.lower(), 'PENDING'), lang)
        basis = dimension_basis(data, kind, groups, lang)
        line = f"- {t['dim'][kind]}{punct} `{level}`"
        if basis:
            line += f"（{basis}）" if zh else f" ({basis})"
        out.append(line)
    issues = [f"{loc(f.get('title'), lang)}（{f.get('id')}）" if zh else f"{loc(f.get('title'), lang)} ({f.get('id')})"
              for _, f in all_findings[:5]]
    out += ['', '**' + t['lbl_main_findings'] + punct + '**', '']
    out += [f"{i}. {x}" for i, x in enumerate(issues, 1)] or ['1. —']
    main_tools = [str(x['name']) for x in tools[:5]]
    out += ['', '**' + t['lbl_main_tools'] + punct + '**', '']
    out += [f"{i}. {x}" for i, x in enumerate(main_tools, 1)] or ['1. —']
    out += ['', '**' + t['lbl_summary'] + punct + '**', '', quote(data.get('conclusion'), lang)]
    return out


# ------------------------------------------------------ finding details

def finding_tools(f, lang):
    entries = [tool for tool in seq(f.get('tools')) if isinstance(tool, dict)]
    headers = ['工具名称', '工具版本', '分析类型', '检测对象', '执行命令', '工具结果', '证据文件'] if lang == 'zh' else [
        'Tool', 'Version', 'Analysis Type', 'Target', 'Command', 'Tool Result', 'Evidence Files']
    rows = [[tool.get('name'), tool.get('version'), tool.get('type'), tool.get('target'),
             tool.get('command'), tool.get('result'), tool.get('evidence_files')] for tool in entries]
    return ['| ' + ' | '.join(headers) + ' |', '|' + '---|' * len(headers)] + [
        '| ' + ' | '.join(cell(x, lang) for x in row) + ' |' for row in
        (rows or [[('未登记问题专属工具' if lang == 'zh' else 'No finding-specific tool recorded')] + ['—'] * 6])]


def reproduction(f, lang):
    zh = lang == 'zh'
    r = obj(f.get('reproduction'))
    runs = [x for x in seq(obj(f.get('stability')).get('run_records')) if isinstance(x, dict)]
    out = [f"**{'复现代码与执行结果' if zh else 'Reproduction Code and Execution Result'}:**", '']
    labels = ['复现范围', '入口文件', '工作目录', '运行依赖', '是否已执行', '退出码', '证据文件'] if zh else [
        'Reproduction Scope', 'Entry File', 'Working Directory', 'Prerequisites', 'Executed', 'Exit Code',
        'Evidence Files']
    values = [r.get('scope'), r.get('entry_file'),
              r.get('working_directory') or (('repro/' + str(f.get('id', ''))) if f.get('id') else '—'),
              r.get('prerequisites') or '—',
              ('有运行记录' if zh else 'Recorded runs') if runs else ('未记录' if zh else 'Not recorded'),
              ', '.join(str(x.get('exit_code', '?')) for x in runs) or '—', r.get('evidence')]
    out += ['| ' + ('项目' if zh else 'Item') + ' | ' + ('内容' if zh else 'Content') + ' |', '|---|---|']
    out += [f"| {label} | {cell(value, lang)} |" for label, value in zip(labels, values)]
    for item in seq(r.get('files')):
        if isinstance(item, dict):
            out += ['', f"**{'复现文件' if zh else 'Reproduction File'}: `{item.get('path', '?')}`**", '']
            out += fence(item.get('content'), item.get('language'))
    out += ['', f"**{'运行命令' if zh else 'Command'}:**", ''] + fence(r.get('command'), 'bash')
    for label, key in [('预期结果' if zh else 'Expected Result', 'expected'),
                       ('实际结果' if zh else 'Actual Result', 'actual')]:
        out += ['', f'**{label}:**', '', quote(r.get(key), lang)]
    limits = f.get('limitations') or r.get('limitations')
    if limits:
        out += ['', f"**{'复现限制' if zh else 'Limitations'}:**", '', quote(limits, lang)]
    return out


def run_records_table(runs, lang):
    zh = lang == 'zh'
    headers = ['Run', 'Seed', '退出码' if zh else 'Exit Code', '耗时(s)' if zh else 'Runtime(s)',
               '结果' if zh else 'Outcome', 'SHA-256', '证据' if zh else 'Evidence']
    return ['', '| ' + ' | '.join(headers) + ' |', '|' + '---|' * len(headers)] + [
        '| ' + ' | '.join(cell(x, lang) for x in row) + ' |' for row in record_rows(runs)]


def stability(f, lang):
    """Stability block with the run_records table and the independent
    cross-validation table (UOV domain logic preserved)."""
    zh = lang == 'zh'
    st = obj(f.get('stability'))
    runs = [r for r in seq(st.get('run_records')) if isinstance(r, dict)]
    floors = {'deterministic': 3, 'stochastic': 30, 'estimator': 2, 'formal': 2, 'side_channel': 5, 'fuzzing': 3}
    successes = sum(r.get('outcome') == 'PASS' for r in runs)
    out = [f"**{'稳定性与循环复核' if zh else 'Stability and Repeated Validation'}:**", '']
    labels = ['验证模式', '稳定性状态', '要求重复次数', '完成次数', '独立 Seed 数', '成功/失败', '稳定性证据'] if zh else [
        'Validation Mode', 'Stability Status', 'Required Runs', 'Completed Runs', 'Independent Seeds',
        'Success/Failure', 'Stability Evidence']
    values = [st.get('kind'), ('已确认' if zh else 'Confirmed') if st.get('confirmed') else
              ('未确认' if zh else 'Unconfirmed'), floors.get(st.get('kind'), '—'), len(runs),
              len({str(r.get('seed')) for r in runs if r.get('seed') is not None}),
              f'{successes}/{len(runs) - successes}', [r.get('output_log') for r in runs]]
    out += ['| ' + ('项目' if zh else 'Item') + ' | ' + ('内容' if zh else 'Content') + ' |', '|---|---|']
    out += [f"| {label} | {cell(value, lang)} |" for label, value in zip(labels, values)]
    if runs:
        out += run_records_table(runs, lang)
    cv = obj(f.get('cross_validation'))
    if cv:
        cruns = [r for r in seq(cv.get('run_records')) if isinstance(r, dict)]
        out += ['', f"**{'独立交叉验证' if zh else 'Independent Cross-Validation'}:**", '']
        clabels = ['状态', '验证方法', '独立于主路径', '校验器', '证据'] if zh else [
            'Status', 'Method', 'Independent from Primary', 'Checker', 'Evidence']
        cvalues = [('有独立记录' if zh else 'Independent runs recorded') if cruns else
                   ('未记录' if zh else 'Not recorded'), cv.get('method'), cv.get('independent'),
                   cv.get('checker_file'), cv.get('evidence')]
        out += ['| ' + ('项目' if zh else 'Item') + ' | ' + ('内容' if zh else 'Content') + ' |', '|---|---|']
        out += [f"| {label} | {cell(value, lang)} |" for label, value in zip(clabels, cvalues)]
        if cruns:
            out += run_records_table(cruns, lang)
    return out


def details(f, kind, lang):
    zh = lang == 'zh'
    punct = '：' if zh else ':'

    def entry(cn, en, value):
        return [f'**{cn if zh else en}{punct}**', '', quote(value, lang), '']

    out = [f"### {f.get('id', '?')}", '']
    out += entry('问题名称', 'Finding Name', f.get('title'))
    out += [f"**{'攻击目标' if zh else 'Attack Objective'}{punct}** `{f.get('attack_objective', '')}`", '']
    out += [f"**{'问题类型' if zh else 'Finding Type'}{punct}** {cell(f.get('problem_type') or kind, lang)}", '']
    out += entry('问题描述', 'Description', f.get('description'))
    out += entry('问题位置', 'Source Location', anchor(f.get('source_anchor')))
    if kind == 'PROOF':
        out += entry('安全性质', 'Security Property', f.get('security_property'))
        out += entry('是否影响原安全结论', 'Affects Original Conclusion', f.get('affects_original_conclusion'))
    if kind == 'CODE':
        locn = obj(f.get('location'))
        if locn:
            out += [f"**{'问题位置' if zh else 'Location'}{punct}**", '']
            out += ['| ' + ('文件' if zh else 'File') + ' | ' + ('函数' if zh else 'Function') + ' | ' +
                    ('行号' if zh else 'Lines') + ' |', '|---|---|---|']
            out += ['| ' + ' | '.join(cell(x, lang) for x in
                    [locn.get('file'), locn.get('function'), str(locn.get('start_line') or '') +
                     ('-' + str(locn['end_line']) if locn.get('end_line') else '')]) + ' |', '']
        if f.get('code_snippet'):
            out += [f"**{'问题代码' if zh else 'Affected Code'}{punct}**", ''] + fence(f['code_snippet'], 'c') + ['']
    out += [f"**{'检测工具' if zh else 'Tools'}{punct}**", ''] + finding_tools(f, lang) + ['']
    out += entry('检测结论', 'Detection Conclusion', f.get('detection_result'))
    if f.get('attack_complexity'):
        ac = obj(f['attack_complexity'])
        out += [f"**{'攻击复杂度' if zh else 'Attack Complexity'}{punct}**", '']
        labels = [('经典时间复杂度', 'Classical Time', 'classical_time'),
                  ('经典空间复杂度', 'Classical Space', 'classical_space'),
                  ('量子时间复杂度', 'Quantum Time', 'quantum_time'),
                  ('量子空间复杂度', 'Quantum Space', 'quantum_space')]
        out += ['| ' + ('指标' if zh else 'Metric') + ' | ' + ('结果' if zh else 'Result') + ' |', '|---|---|']
        out += [f"| {c if zh else e} | {cell(ac.get(k), lang)} |" for c, e, k in labels]
        out += ['']
    out += entry('安全影响', 'Security Impact', f.get('security_impact'))
    out += [f"**{'严重程度' if zh else 'Severity'}{punct}** `{severity(f.get('severity'), lang)}`", '']
    if f.get('fix_recommendation'):
        out += entry('修复建议', 'Remediation', f['fix_recommendation'])
    out += reproduction(f, lang) + [''] + stability(f, lang) + ['']
    return out


def empty_message(data, kind, lang):
    scope = obj(data.get('scope')).get(kind.lower())
    if scope is False:
        return TXT[lang]['no_issue_scope']
    if scope is True:
        return TXT[lang]['no_issue_complete']
    return TXT[lang]['no_issue_incomplete']


def render_section(data, kind, lang):
    """One findings chapter: '# N. title' + '## detailed records' only; the
    global finding-overview table replaces the per-chapter summary tables."""
    t = TXT[lang]
    findings = grouped(data)[kind]
    out = [f"# {t[kind.lower()]}", '', f"## {t[kind.lower() + '_det']}", '']
    if not findings:
        return out + [empty_message(data, kind, lang), '']
    for i, f in enumerate(findings):
        if i:
            out += ['***', '']
        out += details(f, kind, lang)
    return out


def render(data, lang):
    t = TXT[lang]
    out = render_header_basic(data, lang)
    out += ['', '***', '']
    out += render_summary_block(data, lang)
    for kind in KINDS:
        out += ['', '***', ''] + render_section(data, kind, lang)
    return '\n'.join(out).rstrip() + '\n'


def report_slug(value):
    """Use the sourced algorithm name without accepting separators or control chars."""
    name = unicodedata.normalize('NFKC', value if isinstance(value, str) else '')
    safe = ''.join(char if char.isalnum() or char in '-_' else '-' for char in name)
    safe = re.sub('-+', '-', safe).strip('-_')[:64].strip('-_') or 'unknown-algorithm'
    digest = hashlib.sha256(name.encode('utf-8')).hexdigest()[:10]
    return f'{safe}-{digest}'


def is_within(child, parent):
    """Python 3.7-compatible path containment check."""
    child = os.path.abspath(str(child))
    parent = os.path.abspath(str(parent))
    try:
        return os.path.commonpath([child, parent]) == parent
    except ValueError:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest')
    ap.add_argument('--lang', choices=('zh', 'en', 'both'), default='both')
    ap.add_argument('--output', help='single-language target file (requires --lang zh or en)')
    ap.add_argument('--output-dir', required=True)
    args = ap.parse_args()
    if args.output and args.lang == 'both':
        ap.error('--output requires --lang zh or en')
    manifest = Path(args.manifest).resolve(strict=True)
    data = json.loads(manifest.read_text(encoding='utf-8'))
    out = Path(args.output_dir).resolve()
    slug = report_slug(obj(data.get('algorithm')).get('name'))
    if args.output and args.lang in ('zh', 'en'):
        targets = {args.lang: Path(args.output)}
    else:
        targets = {lang: out / f'security_assessment_report_{slug}_{lang}.md'
                   for lang in (('zh', 'en') if args.lang == 'both' else (args.lang,))}
    for target in targets.values():
        if target.is_symlink():
            ap.error('report target must not be a symlink')
        if not is_within(target, manifest.parent):
            ap.error('reports must stay within case directory')
    for lang, target in targets.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(data, lang), encoding='utf-8')
        print(target)


if __name__ == '__main__':
    main()
