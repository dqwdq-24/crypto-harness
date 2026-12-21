"""Hash-based signature assessment integration tests; no cryptanalytic tools needed."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
ASSETS = Path(__file__).resolve().parents[1] / 'assets'

# Canonical output format: H1 title, four numbered main sections, and
# `### {finding id}` per-finding detail headings.
CANONICAL_HEADINGS = {
    'zh': [
        '# 杂凑基后量子密码安全评估报告',
        '# 1. 算法基本信息',
        '## 问题总览', '## 工具使用汇总', '## 评估结论',
        '# 2. 算法设计安全问题及检测工具', '## 设计问题详细记录',
        '# 3. 形式化证明问题及检测工具', '## 形式化证明问题详细记录',
        '# 4. 算法代码安全问题及检测工具', '## 代码问题详细记录',
    ],
    'en': [
        '# Hash-Based Post-Quantum Security Assessment Report', '# 1. Algorithm Basic Information',
        '## Finding Overview', '## Tool Usage Summary', '## Assessment Conclusion',
        '# 2. Algorithm Design Security Findings and Detection Tools', '## Detailed Design Finding Records',
        '# 3. Formal Proof Security Findings and Detection Tools', '## Detailed Formal-Proof Finding Records',
        '# 4. Algorithm Code Security Findings and Detection Tools', '## Detailed Code Finding Records',
    ],
}
DETAIL_HEADING = {'zh': '### {问题编号}', 'en': '### {finding id}'}


def structured_headings(text):
    """Title and numbered section/subsection headings, ignoring detail headings."""
    return [line for line in text.splitlines() if re.match(r'^#{1,2} ', line)]


def invoke(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


class HashSignatureSmoke(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'spec.txt'
        self.source.write_text('SLH-DSA source placeholder for smoke only', encoding='utf-8')
        result = invoke('init_assessment.py', '--source', self.source, '--project-root', self.root,
                        '--algorithm-name', 'SLH-DSA')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.case = Path(result.stdout.strip())
        self.manifest = self.case / 'assessment_manifest.json'

    def report(self, lang):
        return self.case / f'SLH-DSA_security_assessment_report_{lang}.md'

    def test_draft_and_name_specific_report(self):
        data = json.loads(self.manifest.read_text())
        self.assertEqual(data['algorithm']['category'], 'SIGNATURE')
        self.assertEqual(data['algorithm']['family'], 'Hash-based')
        self.assertEqual(data['algorithm']['math_basis'], 'Hash-based')
        self.assertEqual(set(data['priority_tracks']), {'KEY_FORGERY', 'SIGNATURE_FORGERY', 'SECURITY_STRENGTH'})
        self.assertIn('/.hash-pq/cases/', str(self.case))
        self.assertEqual(invoke('inventory_source.py', self.source, '--case-dir', self.case).returncode, 0)
        self.assertEqual(invoke('validate_manifest.py', self.manifest).returncode, 0)
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest, '--final').returncode, 0)
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        for lang in ('zh', 'en'):
            text = self.report(lang).read_text()
            lines = text.splitlines()
            self.assertEqual(structured_headings(text), CANONICAL_HEADINGS[lang])
            self.assertEqual(lines[0], CANONICAL_HEADINGS[lang][0])
            self.assertNotIn('SLH-DSA', lines[0])
            self.assertIn('SLH-DSA', text)
            self.assertTrue(lines[2].startswith('> '))
            self.assertEqual(lines[4], '**{DRAFT / 待验证 | FINAL}**' if lang == 'zh'
                             else '**{DRAFT / PENDING VERIFICATION | FINAL}**')
            self.assertIn('DRAFT', text)
            self.assertIn('SIGNATURE', text)
            self.assertEqual(lines.count('***'), 5)
        self.assertIn('# 2. 算法设计安全问题及检测工具', self.report('zh').read_text())
        self.assertIn('# 4. Algorithm Code Security Findings and Detection Tools', self.report('en').read_text())
        self.assertFalse((self.case / 'security_assessment_report_en.md').exists())
        self.assertEqual(invoke('hash_evidence.py', self.case).returncode, 0)

    def test_reproduction_and_stability(self):
        data = json.loads(self.manifest.read_text())
        data['findings'] = [{
            'id': 'DESIGN-001', 'name': {'zh': '示例', 'en': 'Example'},
            'attack_objective': 'SIGNATURE_FORGERY', 'severity': 'Low',
            **{field: {'zh': '仅测试', 'en': 'smoke only'} for field in
               ('description', 'detection_result', 'security_impact', 'fix_recommendation')},
            'reproduction': {'scope': 'REDUCED_INSTANCE', 'entry_file': 'check.py',
                             'command': 'python3 check.py', 'working_directory': 'repro/DESIGN-001',
                             'expected_result': {'zh': '通过', 'en': 'pass'},
                             'actual_result': {'zh': '通过', 'en': 'pass'},
                             'evidence_files': ['evidence/stability/DESIGN-001/summary.json'],
                             'files': [{'path': 'check.py', 'language': 'python',
                                        'content': "print('HASH_PQ_SMOKE_OK')\n"}]}}]
        self.manifest.write_text(json.dumps(data), encoding='utf-8')
        result = invoke('materialize_reproductions.py', self.manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = invoke('run_stability_suite.py', '--command', 'python3 check.py',
                        '--workdir', self.case / 'repro/DESIGN-001', '--runs', '3',
                        '--kind', 'deterministic', '--expect', 'HASH_PQ_SMOKE_OK',
                        '--output-dir', self.case / 'evidence/stability/DESIGN-001')
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads((self.case / 'evidence/stability/DESIGN-001/summary.json').read_text())
        self.assertEqual(summary['successes'], 3)
        self.assertIn('HASH_PQ_SEED', (SCRIPTS / 'run_stability_suite.py').read_text())
        self.assertEqual(invoke('validate_manifest.py', self.manifest).returncode, 0)
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest, '--final').returncode, 0)
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        self.assertIn('HASH_PQ_SMOKE_OK', self.report('en').read_text())

    def test_external_analysis_pin_and_final_gates(self):
        result = invoke('ensure_security_tools.py', '--project-root', self.root, '--case-dir', self.case)
        self.assertNotEqual(result.returncode, 0)
        installation = json.loads((self.case / 'evidence/tooling/installation.json').read_text())
        self.assertEqual(installation['tools'][0]['name'], 'hash-security-analyzer')
        self.assertEqual(installation['tools'][0]['status'], 'BLOCKED')
        self.assertIn('/.hash-pq/tools', installation['tools_root'])
        self.assertFalse(any('isd' in t['name'] or 'lattice' in t['name'] for t in installation['tools']))
        data = json.loads(self.manifest.read_text())
        data['parameter_sets'] = [{'name': 'SLH-DSA-SHA2-128s'}]
        data['ratings'] = {'design': 'Low', 'proof': 'NOT_APPLICABLE', 'code': 'NOT_APPLICABLE', 'overall': 'Low'}
        data['proof']['claimed'] = True
        data['scope']['proof'] = False
        data['review']['source_faithfulness_signed_off'] = True
        data['algorithm']['name_verified'] = True
        data['conclusion'] = {'zh': '仅测试', 'en': 'smoke only'}
        self.manifest.write_text(json.dumps(data))
        result = invoke('validate_manifest.py', self.manifest, '--final')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('proof: scope mismatches', result.stderr)
        self.assertIn('external_hash_security_analysis', result.stderr)
        self.assertIn('SLH-DSA-SHA2-128s/KEY_FORGERY', result.stderr)
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        self.assertIn('- Overall Risk: `Low`', self.report('en').read_text())

    def test_missing_or_malicious_names_and_collision(self):
        data = json.loads(self.manifest.read_text())
        data['algorithm']['name'] = ''
        self.manifest.write_text(json.dumps(data))
        self.assertNotEqual(invoke('render_report.py', self.manifest).returncode, 0)
        for name in ('../escape', '/tmp/escape', '..\\escape', 'A\n# injected', '  '):
            data['algorithm']['name'] = name
            self.manifest.write_text(json.dumps(data))
            self.assertNotEqual(invoke('render_report.py', self.manifest).returncode, 0, name)
        self.assertFalse((self.root / 'escape_security_assessment_report_en.md').exists())
        for name in ('A+B', 'A B'):
            data['algorithm']['name'] = name
            self.manifest.write_text(json.dumps(data))
            self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        reports = sorted(self.case.glob('a-b-*_security_assessment_report_en.md'))
        self.assertEqual(len(reports), 2)
        data['algorithm']['name'] = 'XMSS'
        self.manifest.write_text(json.dumps(data))
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        self.assertTrue((self.case / 'XMSS_security_assessment_report_en.md').exists())

    def test_final_requires_pinned_executed_hash_analysis(self):
        data = json.loads(self.manifest.read_text())
        data['algorithm']['name_verified'] = True
        data['algorithm']['version'] = 'FIPS-205'
        data['algorithm']['commit'] = 'abc123'
        data['parameter_sets'] = [{'name': 'SLH-DSA-SHA2-128s'}]
        data['review']['source_faithfulness_signed_off'] = True
        data['ratings'] = {'design': 'Low', 'proof': 'NOT_APPLICABLE',
                           'code': 'NOT_APPLICABLE', 'overall': 'Low'}
        data['conclusion'] = {'zh': '测试结论', 'en': 'Test conclusion'}
        data['external_hash_security_tool'] = {'name': 'hash-analyzer', 'version': '1.2.3'}
        self.manifest.write_text(json.dumps(data))
        tool = self.root / 'hash-analyzer'
        tool.write_text('#!/usr/bin/env python3\nimport sys\nprint("hash-analyzer 1.2.3" if "--version" in sys.argv else "SCHEME_HASH_SECURITY_OK")\n')
        tool.chmod(0o755)
        result = invoke('ensure_security_tools.py', '--project-root', self.root, '--case-dir',
                        self.case, '--hash-analyzer', tool)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Tool availability alone never satisfies the final gate.
        self.assertIn('external_hash_security_analysis', invoke('validate_manifest.py', self.manifest, '--final').stderr)
        result = invoke('record_tool_run.py', '--manifest', self.manifest, '--capability',
                        'external_hash_security_analysis', '--tool-name', 'hash-analyzer',
                        '--version', '1.2.3', '--workdir', self.case,
                        '--source-derived', '--scheme-specific', '--command', str(tool), 'SLH-DSA-SHA2-128s')
        self.assertEqual(result.returncode, 0, result.stderr)
        result = invoke('run_stability_suite.py', '--command', f'{sys.executable} {tool} SLH-DSA-SHA2-128s',
                        '--workdir', self.case, '--runs', '3', '--kind', 'deterministic',
                        '--expect', 'SCHEME_HASH_SECURITY_OK', '--output-dir', self.case / 'evidence/stability/campaigns')
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads((self.case / 'evidence/stability/campaigns/summary.json').read_text())
        data = json.loads(self.manifest.read_text())
        for track in ('KEY_FORGERY', 'SIGNATURE_FORGERY', 'SECURITY_STRENGTH'):
            campaign = {'track': track, 'parameter_set': 'SLH-DSA-SHA2-128s',
                        'status': 'CONFIRMED', 'outcome': 'NOT_ESTABLISHED',
                        'detection_result': {'zh': '未确立', 'en': 'not established'},
                        'stability': {'kind': 'deterministic', 'run_records': summary['run_records']},
                        'evidence_files': ['evidence/stability/campaigns/summary.json']}
            if track == 'SIGNATURE_FORGERY':
                campaign['security_game'] = 'EUF-CMA'
            data['campaigns'].append(campaign)
        self.manifest.write_text(json.dumps(data))
        self.assertEqual(invoke('hash_evidence.py', self.case).returncode, 0)
        final = invoke('validate_manifest.py', self.manifest, '--final')
        self.assertEqual(final.returncode, 0, final.stderr)
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        content = self.report('en').read_text()
        self.assertEqual(content.splitlines()[4], '**{DRAFT / PENDING VERIFICATION | FINAL}**')
        self.assertIn('FINAL', content)
        self.assertIn('| Algorithm Version | FIPS-205 |', content)
        self.assertIn('| Commit ID | abc123 |', content)
        data['external_hash_security_tool']['version'] = '9.9.9'
        self.manifest.write_text(json.dumps(data))
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest, '--final').returncode, 0)
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        draft = self.report('en').read_text()
        self.assertEqual(draft.splitlines()[4], '**{DRAFT / PENDING VERIFICATION | FINAL}**')
        self.assertIn('DRAFT', draft)

    def test_templates_match_canonical_headings(self):
        for lang in ('zh', 'en'):
            text = (ASSETS / f'report-template-{lang}.md').read_text(encoding='utf-8')
            expected = list(CANONICAL_HEADINGS[lang])
            expected[0] = text.splitlines()[0]
            self.assertEqual(structured_headings(text), expected)
            details = [line for line in text.splitlines() if line.startswith('### ')]
            self.assertEqual(details, [])
            self.assertEqual(text.splitlines().count('***'), 2)

    def test_unsafe_reproduction_and_non_signature(self):
        data = json.loads(self.manifest.read_text())
        data['algorithm']['category'] = 'KEM'
        self.manifest.write_text(json.dumps(data))
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest).returncode, 0)
        data['algorithm']['category'] = 'SIGNATURE'
        data['findings'] = [{'id': 'DESIGN-001', 'reproduction': {'files': [{'path': '../escape.py', 'content': 'pass'}]}}]
        self.manifest.write_text(json.dumps(data))
        self.assertNotEqual(invoke('materialize_reproductions.py', self.manifest).returncode, 0)
        self.assertFalse((self.case / 'repro/escape.py').exists())


if __name__ == '__main__':
    unittest.main()
