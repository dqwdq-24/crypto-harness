#!/usr/bin/env python3
"""Render multivariate PQC assessment manifests into the flat report layout
shared by assets/report-template-zh.md and assets/report-template-en.md:
  header/status -> 1. basic info -> finding overview / tool usage summary /
  assessment conclusion -> 2. design findings -> 3. formal-proof findings
  -> 4. code findings.

The status marker is always the fixed template placeholder; run
scripts/validate_manifest.py --final separately before claiming a FINAL
assessment. Domain content that used to live in dedicated sections (1.1
scheme structure / priority attack tracks / strength models, 1.2 tool
execution assurance, per-chapter summaries, chapter 5 risk tables and
chapter 6 conclusion) is folded into the basic-information profile row,
the global tool summary and the assessment-conclusion block.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

LEVELS = ('Severe', 'High', 'Medium', 'Low')
LEVEL_ZH = {'Severe': '严重', 'High': '高', 'Medium': '中', 'Low': '低',
            'NOT_APPLICABLE': '不适用'}
LEVEL_EN = {'NOT_APPLICABLE': 'Not applicable'}
ALIGN_OVERVIEW = '| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |'
ALIGN_TOOLS = '| :--- | :--- | :--- | -----: | :----- | :--- |'
TRACKS_BY_PRIMITIVE = {
    'SIGNATURE': ('KEY_FORGERY', 'SIGNATURE_FORGERY', 'SECURITY_STRENGTH'),
    'KEM': ('KEY_RECOVERY', 'KEM_CHALLENGE', 'SECURITY_STRENGTH'),
    'PKE': ('KEY_RECOVERY', 'PKE_CHALLENGE', 'SECURITY_STRENGTH'),
}
TRACK_NAMES = {
    'KEY_FORGERY': ('密钥伪造 / 等价私钥 / 密钥恢复', 'Key Forgery / Equivalent-Key / Key Recovery'),
    'SIGNATURE_FORGERY': ('签名伪造', 'Signature Forgery'),
    'KEY_RECOVERY': ('密钥恢复 / 等价解密能力', 'Key Recovery / Equivalent Decryption'),
    'KEM_CHALLENGE': ('密钥封装挑战 / IND-CPA/CCA', 'KEM Challenge / IND-CPA/CCA'),
    'PKE_CHALLENGE': ('公钥加密挑战 / IND-CPA/CCA', 'PKE Challenge / IND-CPA/CCA'),
    'SECURITY_STRENGTH': ('具体安全强度', 'Concrete Security Strength'),
}
TXT = {
    'zh': {
        'title': '多变量后量子密码算法安全评测报告',
        'intro': ('本报告面向单个多变量后量子密码算法，按构造分流（UOV / Rainbow / MAYO / HFE / GeMSS / 其他）与安全游戏'
                  '优先评测密钥伪造/等价私钥/密钥恢复、签名伪造与具体安全强度，并为每个最终问题给出可执行复现代码、'
                  '循环稳定性验证和可审计证据；结构和证据校验不构成密码学认证。'),
        'status': '**{DRAFT / 待验证 | FINAL}**',
        'basic': '1. 算法基本信息', 'overview': '问题总览', 'tools_sum': '工具使用汇总', 'conclusion': '评估结论',
        'item': '项目', 'content': '内容',
        'lbl_id': '算法编号', 'lbl_name': '算法名称',
        'lbl_track': '构造分流（UOV / Rainbow / MAYO / HFE / GeMSS / 其他）· 原语类型',
        'lbl_math': '数学基础', 'lbl_version': '算法版本',
        'lbl_params': '参数集与安全画像（参数、优先攻击目标、具体强度、结构性攻击族）',
        'lbl_code': '代码版本', 'lbl_date': '评测日期', 'math': '多变量多项式系统',
        'DESIGN': '2. 算法设计安全问题及检测工具', 'DESIGN_det': '设计问题详细记录',
        'PROOF': '3. 形式化证明问题及检测工具', 'PROOF_det': '形式化证明问题详细记录',
        'CODE': '4. 算法代码安全问题及检测工具', 'CODE_det': '代码问题详细记录',
        'no_issue_incomplete': '评测未完成，不能据此认定无问题',
        'scope_na': '不适用（不在本次评估范围内）', 'basis_na': '不在评估范围内',
        'o_hdr': ['问题编号', '类别', '问题名称', '攻击目标', '检测工具', '检测结果', '严重程度', '复现入口'],
        't_hdr': ['工具名称', '工具版本', '工具类别', '检测问题数量', '对应问题编号', '总体结果'],
        'cat_DESIGN': '设计安全', 'cat_PROOF': '形式化证明', 'cat_CODE': '代码实现',
        'km_DESIGN': '设计分析', 'km_PROOF': '形式化证明', 'km_CODE': '代码分析',
        'dim_DESIGN': '算法设计安全', 'dim_PROOF': '形式化证明安全', 'dim_CODE': '算法代码实现安全',
        'dim_overall': '综合风险',
        'lbl_risk': '风险等级', 'lbl_main_findings': '主要问题', 'lbl_main_tools': '主要检测工具',
        'lbl_summary': '评测结论',
        'basis_counts': '问题 {n} 个（{detail}），最高严重程度 {top}',
        'overall_note': '密码学结论须人工审查', 'pending': '暂不评级（评测未完成）',
        'manual': '人工分析/未运行工具', 'no_tool': '未登记问题专属工具',
        'run_records': '运行记录 {n} 条',
        'd_name': '问题名称', 'd_objective': '攻击目标', 'd_type': '问题类型', 'd_description': '问题描述',
        'd_anchor': '来源锚点', 'd_location': '问题位置', 'd_property': '安全性质',
        'd_affects': '是否影响原安全结论', 'd_tools': '检测工具', 'd_result': '检测结论',
        'd_complexity': '攻击复杂度', 'd_impact': '安全影响', 'd_severity': '严重程度',
        'd_fix': '修复建议', 'd_code': '问题代码',
        'cplx_hdr': ['指标', '结果'],
        'cplx': [('经典时间复杂度', 'classical_time'), ('经典空间复杂度', 'classical_space'),
                 ('量子时间复杂度', 'quantum_time'), ('量子空间复杂度', 'quantum_space')],
        'tool_hdr': ['工具名称', '工具版本', '分析类型', '检测对象', '执行命令', '工具结果', '证据文件'],
        'loc_hdr': ['文件', '函数', '行号'],
        'repro': '复现代码与执行结果', 'r_scope': '复现范围', 'r_entry': '入口文件', 'r_workdir': '工作目录',
        'r_prereq': '运行依赖', 'r_ran': '是否已执行', 'r_exit': '退出码', 'r_evidence': '证据文件',
        'ran_yes': '有运行记录', 'ran_no': '未记录', 'r_file': '复现文件', 'r_command': '运行命令',
        'r_expected': '预期结果', 'r_actual': '实际结果', 'r_limits': '复现限制',
        's_title': '稳定性与循环复核',
        's_labels': ['验证模式', '稳定性状态', '要求重复次数', '完成次数', '独立 Seed 数', '成功/失败', '稳定性证据'],
        's_yes': '已确认', 's_no': '未确认',
        'run_hdr': ['Run', 'Seed', '退出码', '耗时(s)', '结果', 'SHA-256', '证据'],
        'cv_title': '独立交叉验证',
        'cv_labels': ['状态', '验证方法', '独立于主路径', '校验器', '证据'],
        'cv_yes': '有独立记录', 'cv_no': '未记录',
        'p_field': '域 q', 'p_v': '醋变量 v', 'p_o': '油变量 o', 'p_n': '变量 n', 'p_m': '方程 m',
        'p_struct': '方案结构', 'p_source': '来源', 'p_anchors': '算法级来源锚点', 'p_scope': '评估范围',
        'p_game': '安全游戏', 'p_camp': '重复活动', 'p_strength': '具体强度',
        'p_classical': '经典强度', 'p_quantum': '量子强度', 'p_attacks': '结构性攻击族',
        'p_app': '适用', 'p_not_app': '不适用', 'p_unknown': '未判定', 'yes': '是', 'no': '否',
    },
    'en': {
        'title': 'Multivariate PQC Algorithm Security Assessment Report',
        'intro': ('This report assesses one multivariate post-quantum cryptographic algorithm by construction track '
                  '(UOV / Rainbow / MAYO / HFE / GeMSS / other) and security game, prioritizing key forgery/equivalent-key/'
                  'key recovery, signature forgery, and concrete security strength, with executable reproduction code, '
                  'repeated stability validation, and auditable evidence for every finding; structural and evidence '
                  'validation is not cryptographic certification.'),
        'status': '**{DRAFT / PENDING VERIFICATION | FINAL}**',
        'basic': '1. Algorithm Basic Information', 'overview': 'Finding Overview',
        'tools_sum': 'Tool Usage Summary', 'conclusion': 'Assessment Conclusion',
        'item': 'Item', 'content': 'Content',
        'lbl_id': 'Algorithm ID', 'lbl_name': 'Algorithm Name',
        'lbl_track': 'Construction Track (UOV / Rainbow / MAYO / HFE / GeMSS / Other) & Primitive',
        'lbl_math': 'Mathematical Basis', 'lbl_version': 'Algorithm Version',
        'lbl_params': ('Parameter Sets & Security Profile (parameters, priority attack tracks, concrete strength, '
                       'structural attack families)'),
        'lbl_code': 'Code Version', 'lbl_date': 'Assessment Date', 'math': 'Multivariate Polynomial Systems',
        'DESIGN': '2. Algorithm Design Security Findings and Detection Tools',
        'DESIGN_det': 'Detailed Design Finding Records',
        'PROOF': '3. Formal Proof Security Findings and Detection Tools',
        'PROOF_det': 'Detailed Formal-Proof Finding Records',
        'CODE': '4. Algorithm Code Security Findings and Detection Tools',
        'CODE_det': 'Detailed Code Finding Records',
        'no_issue_incomplete': 'Assessment is incomplete; absence of findings is not evidence of security.',
        'scope_na': 'Not applicable (outside assessment scope)', 'basis_na': 'outside assessment scope',
        'o_hdr': ['Finding ID', 'Category', 'Finding Name', 'Attack Objective', 'Detection Tool',
                  'Detection Result', 'Severity', 'Reproduction Entry'],
        't_hdr': ['Tool Name', 'Tool Version', 'Tool Category', 'Findings Detected',
                  'Corresponding Finding IDs', 'Overall Result'],
        'cat_DESIGN': 'Design', 'cat_PROOF': 'Formal Proof', 'cat_CODE': 'Implementation',
        'km_DESIGN': 'Design Analysis', 'km_PROOF': 'Formal Verification', 'km_CODE': 'Code Analysis',
        'dim_DESIGN': 'Algorithm Design', 'dim_PROOF': 'Formal Proof', 'dim_CODE': 'Implementation Code',
        'dim_overall': 'Overall Risk',
        'lbl_risk': 'Risk Levels', 'lbl_main_findings': 'Main Findings', 'lbl_main_tools': 'Main Tools',
        'lbl_summary': 'Assessment Conclusion',
        'basis_counts': '{n} findings ({detail}), highest severity {top}',
        'overall_note': 'cryptographic conclusions require human review', 'pending': 'Pending (assessment incomplete)',
        'manual': 'Manual analysis / tool not executed', 'no_tool': 'No finding-specific tool recorded',
        'run_records': '{n} run records',
        'd_name': 'Finding Name', 'd_objective': 'Attack Objective', 'd_type': 'Finding Type',
        'd_description': 'Description', 'd_anchor': 'Source Anchor', 'd_location': 'Location',
        'd_property': 'Security Property', 'd_affects': 'Affects Original Conclusion', 'd_tools': 'Tools',
        'd_result': 'Detection Conclusion', 'd_complexity': 'Attack Complexity', 'd_impact': 'Security Impact',
        'd_severity': 'Severity', 'd_fix': 'Remediation', 'd_code': 'Affected Code',
        'cplx_hdr': ['Metric', 'Result'],
        'cplx': [('Classical Time', 'classical_time'), ('Classical Space', 'classical_space'),
                 ('Quantum Time', 'quantum_time'), ('Quantum Space', 'quantum_space')],
        'tool_hdr': ['Tool', 'Version', 'Analysis Type', 'Target', 'Command', 'Tool Result', 'Evidence Files'],
        'loc_hdr': ['File', 'Function', 'Lines'],
        'repro': 'Reproduction Code and Execution Result', 'r_scope': 'Reproduction Scope', 'r_entry': 'Entry File',
        'r_workdir': 'Working Directory', 'r_prereq': 'Prerequisites', 'r_ran': 'Executed', 'r_exit': 'Exit Code',
        'r_evidence': 'Evidence Files', 'ran_yes': 'Recorded runs', 'ran_no': 'Not recorded',
        'r_file': 'Reproduction File', 'r_command': 'Command', 'r_expected': 'Expected Result',
        'r_actual': 'Actual Result', 'r_limits': 'Limitations',
        's_title': 'Stability and Repeated Validation',
        's_labels': ['Validation Mode', 'Stability Status', 'Required Runs', 'Completed Runs',
                     'Independent Seeds', 'Success/Failure', 'Stability Evidence'],
        's_yes': 'Confirmed', 's_no': 'Unconfirmed',
        'run_hdr': ['Run', 'Seed', 'Exit Code', 'Runtime(s)', 'Outcome', 'SHA-256', 'Evidence'],
        'cv_title': 'Independent Cross-Validation',
        'cv_labels': ['Status', 'Method', 'Independent from Primary', 'Checker', 'Evidence'],
        'cv_yes': 'Independent runs recorded', 'cv_no': 'Not recorded',
        'p_field': 'Field q', 'p_v': 'Vinegar v', 'p_o': 'Oil o', 'p_n': 'Variables n', 'p_m': 'Equations m',
        'p_struct': 'Scheme structure', 'p_source': 'Source', 'p_anchors': 'Algorithm-level source anchors',
        'p_scope': 'Assessment scope', 'p_game': 'game', 'p_camp': 'campaigns', 'p_strength': 'Concrete strength',
        'p_classical': 'Classical', 'p_quantum': 'Quantum', 'p_attacks': 'Structural attack families',
        'p_app': 'Applicable', 'p_not_app': 'Not applicable', 'p_unknown': 'Unknown', 'yes': 'yes', 'no': 'no',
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
        if 'en' in value:
            return str(value['en'])
        if 'zh' in value:
            return str(value['zh'])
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


def table(headers, rows, lang):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '---|' * len(headers)]
    return out + ['| ' + ' | '.join(cell(x, lang) for x in row) + ' |' for row in rows]


def severity(value, lang):
    if not value or value == 'PENDING':
        return TXT[lang]['pending']
    return LEVEL_ZH.get(value, value) if lang == 'zh' else LEVEL_EN.get(value, value)


def anchor(value):
    a = obj(value)
    return ' / '.join(str(a[k]) for k in ('source_file', 'locator', 'claim') if a.get(k)) or '—'


def grouped(data):
    groups = {'DESIGN': [], 'PROOF': [], 'CODE': []}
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


def tools_text(f, lang):
    vals = [loc(t.get('name'), lang) for t in seq(f.get('tools')) if isinstance(t, dict) and t.get('name')]
    return ', '.join(vals) or TXT[lang]['manual']


def param_profile(data, lang):
    """Condensed per-parameter security profile for the single chapter-1
    basic-information row (replaces the old 1.1 subsection data): structure
    and sources, priority attack tracks, concrete strength, structural
    attack families, plus algorithm-level anchors and assessment scope."""
    t = TXT[lang]
    zh = lang == 'zh'
    c1 = '，' if zh else ', '
    c2 = '；' if zh else '; '
    a = obj(data.get('algorithm'))
    lines = []
    anchors = [anchor(x) for x in seq(a.get('source_anchors'))]
    if any(x != '—' for x in anchors):
        lines.append(t['p_anchors'] + ': ' + '; '.join(x for x in anchors if x != '—'))
    primitive = a.get('primitive') or 'SIGNATURE'
    for p in [x for x in seq(data.get('parameter_sets')) if isinstance(x, dict)]:
        pid = str(p.get('id') or '—')
        uov_style = a.get('family') == 'UOV' or p.get('v') is not None or p.get('o') is not None
        parts = [t['p_field'] + '=' + str(p.get('field_q') or '—')]
        if uov_style:
            parts += [t['p_v'] + '=' + str(p.get('v') or '—'), t['p_o'] + '=' + str(p.get('o') or '—')]
            ext = obj(p.get('extension_field')).get('definition')
            if ext:
                parts.append(loc(ext, lang))
        else:
            parts += [t['p_n'] + '=' + str(p.get('variables') or '—'), t['p_m'] + '=' + str(p.get('equations') or '—')]
            struct = obj(p.get('structure_profile')).get('name')
            if struct:
                parts.append(t['p_struct'] + '=' + loc(struct, lang))
        src = ', '.join(x for x in (anchor(s) for s in seq(p.get('data_sources'))) if x != '—')
        if src:
            parts.append(t['p_source'] + ': ' + src)
        lines.append(pid + ': ' + c1.join(parts))
        for track_name in TRACKS_BY_PRIMITIVE.get(primitive, ()):
            rec = next((x for x in seq(p.get('priority_tracks'))
                        if isinstance(x, dict) and x.get('track') == track_name), {})
            game = obj(rec.get('game')).get('type') or '—'
            camps = c2.join("{0}:{1}".format(obj(c).get('kind', '?'), len(seq(obj(c).get('run_records'))))
                            for c in seq(rec.get('campaigns'))) or '—'
            state = str(rec.get('status') or 'PENDING')
            if zh:
                lines.append(pid + '·' + TRACK_NAMES[track_name][0] + ': ' + state +
                             '（' + t['p_game'] + ' ' + str(game) + '；' + t['p_camp'] + ' ' + camps + '）')
            else:
                lines.append(pid + '·' + TRACK_NAMES[track_name][1] + ': ' + state +
                             ' (' + t['p_game'] + ' ' + str(game) + '; ' + t['p_camp'] + ' ' + camps + ')')
        strength = obj(p.get('security_strength'))
        bits = []
        for mode, label in (('classical', t['p_classical']), ('quantum', t['p_quantum'])):
            estimate = obj(strength.get(mode)).get('estimate_bits')
            if estimate is not None:
                bits.append(str(label) + ' ' + str(estimate) + 'bit')
        if bits:
            lines.append(pid + '·' + t['p_strength'] + ': ' + c2.join(bits))
        attacks = [x for x in seq(strength.get('attacks')) if isinstance(x, dict)]
        if attacks:
            defs = []
            for atk in attacks:
                applicable = atk.get('applicable')
                state = t['p_app'] if applicable is True else t['p_not_app'] if applicable is False else t['p_unknown']
                ev = ', '.join(seq(atk.get('exclusion_evidence'))) or anchor(atk.get('source_anchor'))
                defs.append(str(atk.get('name')) + '=' + str(state) + ('[' + ev + ']' if ev and ev != '—' else ''))
            lines.append(pid + '·' + t['p_attacks'] + ': ' + c2.join(defs))
    scope = obj(data.get('scope'))
    if scope:
        fmt = lambda v: (t['yes'] if v is True else t['no'] if v is False else str(v))
        lines.append(t['p_scope'] + ': ' + c1.join("{0}={1}".format(k, fmt(v)) for k, v in scope.items()))
    return '\n'.join(lines) if lines else '—'


def render_header_basic(data, lang):
    """Title, intro quote, fixed status marker and the single 9-row
    chapter-1 basic information table (domain labels, no 1.x subsections)."""
    t = TXT[lang]
    a = obj(data.get('algorithm'))
    family = a.get('family') or '—'
    primitive = a.get('primitive') or ('SIGNATURE (legacy UOV)' if a.get('family') == 'UOV' else '—')
    out = ['# ' + t['title'], '', '> ' + t['intro'], '', t['status'], '', '***', '', '# ' + t['basic'], '',
           '| ' + t['item'] + ' | ' + t['content'] + ' |', '|---|---|']
    rows = [
        (t['lbl_id'], a.get('id') or '—'),
        (t['lbl_name'], a.get('name') or '—'),
        (t['lbl_track'], str(family) + ' / ' + str(primitive)),
        (t['lbl_math'], a.get('math_basis') or t['math']),
        (t['lbl_version'], a.get('version') or '—'),
        (t['lbl_params'], param_profile(data, lang)),
        (t['lbl_code'], a.get('code_version') or '—'),
        ('Commit ID', a.get('commit_id') or '—'),
        (t['lbl_date'], data.get('assessment_date') or '—'),
    ]
    out += ['| ' + cell(k, lang) + ' | ' + cell(v, lang) + ' |' for k, v in rows]
    return out


def render_tools_table(f, lang):
    t = TXT[lang]
    entries = [tool for tool in seq(f.get('tools')) if isinstance(tool, dict)]
    rows = [[tool.get('name'), tool.get('version'), tool.get('type'), tool.get('target'),
             tool.get('command'), tool.get('result'), tool.get('evidence_files')] for tool in entries]
    return table(t['tool_hdr'], rows or [[t['no_tool']] + ['—'] * 6], lang)


def render_reproduction(f, lang):
    t = TXT[lang]
    zh = lang == 'zh'
    r = obj(f.get('reproduction'))
    runs = [x for x in seq(obj(f.get('stability')).get('run_records')) if isinstance(x, dict)]
    colon = '：' if zh else ':'
    out = ['**' + t['repro'] + '**' + colon, '']
    labels = [t['r_scope'], t['r_entry'], t['r_workdir'], t['r_prereq'], t['r_ran'], t['r_exit'], t['r_evidence']]
    values = [r.get('scope'), r.get('entry_file'),
              r.get('working_directory') or (('repro/' + str(f.get('id', ''))) if f.get('id') else '—'),
              r.get('prerequisites') or '—',
              t['ran_yes'] if runs else t['ran_no'],
              ', '.join(str(x.get('exit_code', '?')) for x in runs) or '—',
              r.get('evidence')]
    out += table([t['item'], t['content']], list(zip(labels, values)), lang)
    for item in seq(r.get('files')):
        if isinstance(item, dict):
            out += ['', '**' + t['r_file'] + ': `' + str(item.get('path', '?')) + '`**', '']
            out += fence(item.get('content'), item.get('language'))
    out += ['', '**' + t['r_command'] + ':**', ''] + fence(r.get('command'), 'bash')
    for label, key in ((t['r_expected'], 'expected'), (t['r_actual'], 'actual')):
        out += ['', '**' + label + ':**', '', quote(r.get(key), lang)]
    limits = f.get('limitations') or r.get('limitations')
    if limits:
        out += ['', '**' + t['r_limits'] + ':**', '', quote(limits, lang)]
    return out


def render_stability(f, lang):
    """Stability table plus repeated-run records and, for Severe/High
    findings, the independent cross-validation block with its own runs."""
    t = TXT[lang]
    zh = lang == 'zh'
    st = obj(f.get('stability'))
    runs = [r for r in seq(st.get('run_records')) if isinstance(r, dict)]
    floors = {'deterministic': 3, 'stochastic': 30, 'estimator': 2, 'formal': 2, 'side_channel': 5, 'fuzzing': 3}
    successes = sum(r.get('outcome') == 'PASS' for r in runs)
    out = ['**' + t['s_title'] + ':**', '']
    values = [st.get('kind'),
              t['s_yes'] if st.get('confirmed') else t['s_no'],
              floors.get(st.get('kind'), '—'), len(runs),
              len({str(r.get('seed')) for r in runs if r.get('seed') is not None}),
              str(successes) + '/' + str(len(runs) - successes),
              [r.get('output_log') for r in runs]]
    out += table([t['item'], t['content']], list(zip(t['s_labels'], values)), lang)
    if runs:
        out += ['', *table(t['run_hdr'], record_rows(runs), lang)]
    cv = obj(f.get('cross_validation'))
    if cv:
        cruns = [r for r in seq(cv.get('run_records')) if isinstance(r, dict)]
        out += ['', '**' + t['cv_title'] + ':**', '']
        cvalues = [t['cv_yes'] if cruns else t['cv_no'], cv.get('method'), cv.get('independent'),
                   cv.get('checker_file'), cv.get('evidence')]
        out += table([t['item'], t['content']], list(zip(t['cv_labels'], cvalues)), lang)
        if cruns:
            out += ['', *table(t['run_hdr'], record_rows(cruns), lang)]
    return out


def render_finding_detail(f, kind, lang):
    t = TXT[lang]
    zh = lang == 'zh'
    punct = '：' if zh else ':'

    def entry(label, value):
        return ['**' + label + punct + '**', '', quote(value, lang), '']

    out = ['### ' + str(f.get('id', '?')), '']
    out += entry(t['d_name'], f.get('title') or f.get('name'))
    out += entry(t['d_objective'], f.get('attack_objective'))
    out += entry(t['d_type'], f.get('problem_type') or kind)
    out += entry(t['d_description'], f.get('description'))
    out += entry(t['d_anchor'], anchor(f.get('source_anchor')))
    if kind == 'PROOF':
        out += entry(t['d_property'], f.get('security_property'))
        out += entry(t['d_affects'], f.get('affects_original_conclusion'))
    if kind == 'CODE':
        location = obj(f.get('location'))
        if location:
            out += ['**' + t['d_location'] + punct + '**', '']
            out += table(t['loc_hdr'],
                         [[location.get('file'), location.get('function'),
                           str(location.get('start_line') or '') +
                           ('-' + str(location['end_line']) if location.get('end_line') else '')]], lang)
            out += ['']
        if f.get('code_snippet'):
            out += ['**' + t['d_code'] + punct + '**', ''] + fence(f['code_snippet'], 'c') + ['']
    out += ['**' + t['d_tools'] + punct + '**', ''] + render_tools_table(f, lang) + ['']
    out += entry(t['d_result'], f.get('detection_result'))
    complexity = obj(f.get('attack_complexity'))
    if complexity:
        out += ['**' + t['d_complexity'] + punct + '**', '']
        out += table(t['cplx_hdr'], [[c, complexity.get(k)] for c, k in t['cplx']], lang) + ['']
    out += entry(t['d_impact'], f.get('security_impact'))
    out += ['**' + t['d_severity'] + punct + '** `' + severity(f.get('severity'), lang) + '`', '']
    if f.get('fix_recommendation'):
        out += entry(t['d_fix'], f['fix_recommendation'])
    out += render_reproduction(f, lang) + [''] + render_stability(f, lang) + ['']
    return out


def render_section(data, kind, lang):
    """One findings chapter: '# N. title' + '## detailed records' only; the
    global finding-overview table replaces the per-chapter summary tables."""
    t = TXT[lang]
    findings = grouped(data)[kind]
    scope = obj(data.get('scope')).get(kind.lower())
    out = ['# ' + t[kind], '', '## ' + t[kind + '_det'], '']
    if not findings:
        out += [t['scope_na'] if scope is False else t['no_issue_incomplete'], '']
        return out
    for i, f in enumerate(findings):
        if i:
            out += ['***', '']
        out += render_finding_detail(f, kind, lang)
    return out


def case_tools(data):
    """Scheme-level tool executions: strength estimators (per parameter set),
    proof obligations, and code capabilities (build/KAT, static analysis,
    sanitizers, dynamic analysis, fuzzing)."""
    items = []
    for param in seq(data.get('parameter_sets')):
        if not isinstance(param, dict):
            continue
        ref = 'STRENGTH:' + str(param.get('id') or 'param')
        for tool in seq(obj(obj(param).get('security_strength')).get('external_tools')):
            if isinstance(tool, dict):
                items.append({'name': tool.get('name'), 'version': tool.get('version'), 'kind': 'DESIGN', 'ref': ref,
                              'runs': seq(tool.get('run_records')), 'evidence': tool.get('output_log')})
    for i, obligation in enumerate(seq(obj(data.get('proof')).get('obligations')), 1):
        if isinstance(obligation, dict):
            runs = seq(obligation.get('execution_records'))
            items.append({'name': obligation.get('method'), 'version': '', 'kind': 'PROOF',
                          'ref': 'OBLIGATION:' + str(i), 'runs': runs, 'evidence': obligation.get('evidence')})
    for name in ('build_kat', 'static', 'sanitizer', 'dynamic', 'fuzzing'):
        capability = obj(data.get('code')).get(name)
        entries = capability if isinstance(capability, list) else [capability]
        for entry in entries:
            if isinstance(entry, dict):
                items.append({'name': entry.get('tool') or entry.get('name') or name, 'version': entry.get('version'),
                              'kind': 'CODE', 'ref': 'CAPABILITY:' + name,
                              'runs': seq(entry.get('run_records')), 'evidence': entry.get('evidence')})
    return items


def derive_tools(data):
    """Aggregate finding-level tools and scheme-level executions into the
    global tool-usage rows, keyed by name+version, keeping kinds, linked
    finding/capability references and overall results."""
    agg = {}

    def add(name, version, kind, issue, results=()):
        if not name:
            return
        key = (str(name), str(version or ''))
        rec = agg.setdefault(key, {'name': name, 'version': version, 'kinds': set(),
                                   'issues': set(), 'results': []})
        rec['kinds'].add(kind)
        if issue:
            rec['issues'].add(str(issue))
        rec['results'].extend(r for r in results if r)

    for kind in ('DESIGN', 'PROOF', 'CODE'):
        for f in grouped(data)[kind]:
            for tool in seq(f.get('tools')):
                if isinstance(tool, dict):
                    add(tool.get('name') or tool.get('tool_id'), tool.get('version'), kind,
                        f.get('id'), [tool.get('result')])
    for item in case_tools(data):
        results = []
        if item['runs']:
            results.append({'zh': TXT['zh']['run_records'].format(n=len(item['runs'])),
                            'en': TXT['en']['run_records'].format(n=len(item['runs']))})
        if item['evidence']:
            results.append(item['evidence'])
        add(item['name'], item['version'], item['kind'], item['ref'], results)
    return list(agg.values())


def render_summary_block(data, lang):
    """Finding overview, tool usage summary and assessment conclusion — the
    three sections the flat template places right after chapter 1."""
    t = TXT[lang]
    zh = lang == 'zh'
    punct = '：' if zh else ':'
    groups = grouped(data)
    ratings = obj(data.get('ratings'))
    scope = obj(data.get('scope'))
    all_findings = [(kind, f) for kind in ('DESIGN', 'PROOF', 'CODE') for f in groups[kind]]
    tools = derive_tools(data)

    out = ['## ' + t['overview'], '', '| ' + ' | '.join(t['o_hdr']) + ' |', ALIGN_OVERVIEW]
    for kind, f in all_findings:
        values = [f.get('id'), t['cat_' + kind], f.get('title') or f.get('name'),
                  f.get('attack_objective') or '—', tools_text(f, lang),
                  f.get('detection_result') or '—', severity(f.get('severity'), lang),
                  obj(f.get('reproduction')).get('entry_file') or '—']
        out.append('| ' + ' | '.join(cell(v, lang) for v in values) + ' |')

    out += ['', '## ' + t['tools_sum'], '', '| ' + ' | '.join(t['t_hdr']) + ' |', ALIGN_TOOLS]
    for tool in tools:
        overall = '; '.join(loc(x, lang) for x in tool['results'][:3]) or '—'
        values = [tool['name'], tool['version'] or '—',
                  ', '.join(t['km_' + k] for k in sorted(tool['kinds'])),
                  len(tool['issues']), ', '.join(sorted(tool['issues'])), overall]
        out.append('| ' + ' | '.join(cell(v, lang) for v in values) + ' |')

    a = obj(data.get('algorithm'))
    out += ['', '## ' + t['conclusion'], '',
            '**' + str(a.get('id', '') or '') + ' — ' + (loc(a.get('name'), lang) or '—') + '**', '']
    out.append('**' + t['lbl_risk'] + punct + '**')
    for kind in ('DESIGN', 'PROOF', 'CODE', 'overall'):
        findings = groups[kind] if kind != 'overall' else [f for _, f in all_findings]
        if kind != 'overall' and scope.get(kind.lower()) is False:
            basis = t['basis_na']
        else:
            counts = ', '.join(severity(level, lang) + ' ' + str(sum(f.get('severity') == level for f in findings))
                               for level in LEVELS)
            top = highest(findings)
            basis = t['basis_counts'].format(n=len(findings), detail=counts,
                                             top=severity(top, lang) if top else '—')
            if kind == 'overall':
                basis += '；' + t['overall_note'] if zh else '; ' + t['overall_note']
        level = severity(ratings.get(kind.lower(), 'PENDING'), lang)
        out.append('- ' + t['dim_' + kind] + punct + ' `' + level + '`' +
                   ('（' + basis + '）' if zh else ' (' + basis + ')'))
    out += ['', '**' + t['lbl_main_findings'] + punct + '**', '']
    out += [(str(i) + '. ' + loc(f.get('title') or f.get('name'), lang) +
             ('（' + str(f.get('id')) + '）' if zh else ' (' + str(f.get('id')) + ')'))
            for i, (_, f) in enumerate(all_findings[:5], 1)] or ['1. —']
    out += ['', '**' + t['lbl_main_tools'] + punct + '**', '']
    out += [str(i) + '. ' + loc(tool['name'], lang) for i, tool in enumerate(tools[:5], 1)] or ['1. —']
    out += ['', '**' + t['lbl_summary'] + punct + '**', '', quote(data.get('conclusion'), lang)]
    return out


def render(data, lang):
    if lang not in TXT:
        raise ValueError('language must be zh or en')
    out = render_header_basic(data, lang)
    out += ['', '***', '']
    out += render_summary_block(data, lang)
    for kind in ('DESIGN', 'PROOF', 'CODE'):
        out += ['', '***', ''] + render_section(data, kind, lang)
    return '\n'.join(out).rstrip() + '\n'


def report_slug(value):
    """Keep the assessed algorithm visible without accepting path separators/control chars."""
    name = unicodedata.normalize('NFKC', value if isinstance(value, str) else '')
    safe = ''.join(char if char.isalnum() or char in '-_' else '-' for char in name)
    safe = re.sub('-+', '-', safe).strip('-_')[:64].strip('-_') or 'unknown-algorithm'
    digest = hashlib.sha256(name.encode('utf-8')).hexdigest()[:10]
    return safe + '-' + digest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest')
    ap.add_argument('--output-dir', required=True)
    args = ap.parse_args()
    manifest = Path(args.manifest).resolve(strict=True)
    data = json.loads(manifest.read_text(encoding='utf-8'))
    out = Path(args.output_dir).resolve()
    try:
        out.relative_to(manifest.parent)
    except ValueError:
        ap.error('reports must stay within case directory')
    out.mkdir(parents=True, exist_ok=True)
    slug = report_slug(obj(data.get('algorithm')).get('name'))
    langs = ('zh', 'en')
    targets = [out / ('security_assessment_report_' + slug + '_' + lang + '.md') for lang in langs]
    for target in targets:
        if target.is_symlink():
            ap.error('report target must not be a symlink')
    for lang, target in zip(langs, targets):
        target.write_text(render(data, lang), encoding='utf-8')
        print(target)
    print('Rendered with the fixed template status marker {DRAFT / 待验证 | FINAL}; '
          'run scripts/validate_manifest.py --final before claiming a FINAL assessment.',
          file=sys.stderr)


if __name__ == '__main__':
    main()
