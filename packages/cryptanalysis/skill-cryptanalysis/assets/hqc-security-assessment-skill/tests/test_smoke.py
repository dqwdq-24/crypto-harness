"""Integration smoke tests: isolated cases, no external cryptanalytic tools required."""
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


def invoke(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


class HQCSmoke(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'spec.txt'
        self.source.write_text('HQC source placeholder for smoke only', encoding='utf-8')
        result = invoke('init_assessment.py', '--source', self.source, '--project-root', self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.case = Path(result.stdout.strip())
        self.manifest = self.case / 'assessment_manifest.json'

    def test_intake_draft_reports(self):
        manifest = json.loads(self.manifest.read_text())
        self.assertEqual(manifest['algorithm']['category'], 'KEM')
        self.assertEqual(manifest['algorithm']['math_basis'], 'Code-based/HQC')
        self.assertEqual(set(manifest['priority_tracks']), {'KEY_RECOVERY', 'CIPHERTEXT_FORGERY', 'SECURITY_STRENGTH'})
        self.assertEqual(invoke('inventory_source.py', self.source, '--case-dir', self.case).returncode, 0)
        self.assertEqual(invoke('validate_manifest.py', self.manifest).returncode, 0)
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest, '--final').returncode, 0)
        report = invoke('render_report.py', self.manifest)
        self.assertEqual(report.returncode, 0, report.stderr)
        for lang in ('zh', 'en'):
            content = (self.case / f'security_assessment_report_{lang}.md').read_text()
            self.assertIn('DRAFT', content)
            self.assertIn('KEM', content)
            template = (SCRIPTS.parent / 'assets' / f'report-template-{lang}.md').read_text()
            headings = lambda s: re.findall(r'^#{1,2} [1-6](?:\.[1-3]|\.) .+$', s, re.M)
            self.assertEqual(headings(content), headings(template))
            self.assertEqual(len(headings(content)), 4)
        self.assertEqual(invoke('hash_evidence.py', self.case).returncode, 0)

    def test_reproduction_and_stability(self):
        data = json.loads(self.manifest.read_text())
        data['findings'] = [{
            'id': 'DESIGN-001', 'name': {'zh': '示例', 'en': 'Example'},
            'attack_objective': 'CIPHERTEXT_FORGERY', 'severity': 'Low',
            **{field: {'zh': '仅测试', 'en': 'smoke only'} for field in
               ('description', 'detection_result', 'security_impact', 'fix_recommendation')},
            'reproduction': {'scope': 'REDUCED_INSTANCE', 'entry_file': 'check.py',
                             'command': 'python3 check.py', 'working_directory': 'repro/DESIGN-001',
                             'expected_result': {'zh': '通过', 'en': 'pass'},
                             'actual_result': {'zh': '通过', 'en': 'pass'},
                             'evidence_files': ['evidence/stability/DESIGN-001/summary.json'],
                             'files': [{'path': 'check.py', 'language': 'python',
                                        'content': "print('HQC_SMOKE_OK')\n"}]}}]
        self.manifest.write_text(json.dumps(data), encoding='utf-8')
        result = invoke('materialize_reproductions.py', self.manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = invoke('run_stability_suite.py', '--command', 'python3 check.py',
                        '--workdir', self.case / 'repro/DESIGN-001', '--runs', '3',
                        '--kind', 'deterministic', '--expect', 'HQC_SMOKE_OK',
                        '--output-dir', self.case / 'evidence/stability/DESIGN-001')
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads((self.case / 'evidence/stability/DESIGN-001/summary.json').read_text())
        self.assertEqual(summary['successes'], 3)
        self.assertIn('HQC_SEED', (SCRIPTS / 'run_stability_suite.py').read_text())
        self.assertEqual(invoke('validate_manifest.py', self.manifest).returncode, 0)
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest, '--final').returncode, 0)
        self.assertEqual(invoke('render_report.py', self.manifest).returncode, 0)
        en = (self.case / 'security_assessment_report_en.md').read_text()
        zh = (self.case / 'security_assessment_report_zh.md').read_text()
        self.assertIn('HQC_SMOKE_OK', en)
        self.assertIn('## Detailed Design Finding Records', en)
        self.assertIn('Stability and Repeated Validation', en)
        self.assertIn('DESIGN-001', zh)
        self.assertIn('低', zh)
        self.assertIn('暂不评级（评测未完成）', zh)

    def test_tool_inventory_requires_external_code_estimator(self):
        result = invoke('ensure_security_tools.py', '--project-root', self.root, '--case-dir', self.case)
        self.assertNotEqual(result.returncode, 0)
        installation = json.loads((self.case / 'evidence/tooling/installation.json').read_text())
        self.assertEqual(installation['tools'][0]['name'], 'isd-estimator')
        self.assertEqual(installation['tools'][0]['status'], 'BLOCKED')
        self.assertFalse(any('lattice' in t['name'] for t in installation['tools']))

    def test_final_rejects_missing_capabilities_and_false_scope(self):
        data = json.loads(self.manifest.read_text())
        data['parameter_sets'] = [{'name': 'HQC-128'}]
        data['ratings'] = {'design': 'Low', 'proof': 'NOT_APPLICABLE', 'code': 'NOT_APPLICABLE', 'overall': 'Low'}
        data['proof']['claimed'] = True
        data['scope']['proof'] = False
        data['review']['source_faithfulness_signed_off'] = True
        data['conclusion'] = {'zh': '仅测试', 'en': 'smoke only'}
        self.manifest.write_text(json.dumps(data))
        result = invoke('validate_manifest.py', self.manifest, '--final')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('proof: scope mismatches', result.stderr)
        self.assertIn('external_isd_estimator', result.stderr)
        self.assertIn('HQC-128/KEY_RECOVERY', result.stderr)

    def test_reject_unsafe_reproduction_and_non_kem(self):
        data = json.loads(self.manifest.read_text())
        data['algorithm']['category'] = 'SIGNATURE'
        self.manifest.write_text(json.dumps(data))
        self.assertNotEqual(invoke('validate_manifest.py', self.manifest).returncode, 0)
        data['algorithm']['category'] = 'KEM'
        data['findings'] = [{'id': 'DESIGN-001', 'reproduction': {'files': [{'path': '../escape.py', 'content': 'pass'}]}}]
        self.manifest.write_text(json.dumps(data))
        self.assertNotEqual(invoke('materialize_reproductions.py', self.manifest).returncode, 0)
        self.assertFalse((self.case / 'repro/escape.py').exists())


if __name__ == '__main__':
    unittest.main()
