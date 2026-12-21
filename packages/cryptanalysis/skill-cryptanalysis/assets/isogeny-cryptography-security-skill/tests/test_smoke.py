"""Smoke checks: draft is not final and bilingual report names are safe."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from render_report import slug_for


def run(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)


class SkillSmoke(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source.txt'
        self.source.write_text('Dummy specification, no cryptanalytic evidence', encoding='utf-8')
        result = run('init_assessment.py', '--source', self.source, '--project-root', self.root,
                     '--name', 'SIKEp434', '--family', 'SIDH-SIKE', '--category', 'KEM')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.case = Path(result.stdout.strip())
        self.manifest = self.case / 'assessment_manifest.json'

    def test_draft_reports_match_lattice_layout(self):
        self.assertEqual(run('validate_manifest.py', self.manifest).returncode, 0)
        self.assertNotEqual(run('validate_manifest.py', self.manifest, '--final').returncode, 0)
        rendered = run('render_report.py', self.manifest)
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        for lang in ('zh', 'en'):
            report = self.case / f'{slug_for("SIKEp434")}_security_assessment_report_{lang}.md'
            content = report.read_text(encoding='utf-8')
            template = (ROOT / 'assets' / f'report-template-{lang}.md').read_text(encoding='utf-8')
            headings = lambda value: re.findall(r'^#{1,2} [1-6](?:\.[1-3])?\.? .+$', value, re.M)
            self.assertEqual(headings(content), headings(template))
            self.assertEqual(len(headings(content)), 4)
            self.assertIn('SIKEp434', content)
            self.assertIn('DRAFT', content)
            self.assertIn('CIPHERTEXT_ATTACK', content)

    def test_signature_routing_and_safe_algorithm_names(self):
        self.assertNotEqual(slug_for('方案/../evil'), '方案/../evil')
        self.assertNotIn('/', slug_for('方案/../evil'))
        self.assertNotEqual(slug_for('a/b'), slug_for('a-b'))
        data = json.loads(self.manifest.read_text())
        data['algorithm'].update(category='SIGNATURE', family='SQIsign', name='SQIsign/../../evil')
        data['priority_tracks'] = {'KEY_FORGERY': [], 'SIGNATURE_FORGERY': [], 'SECURITY_STRENGTH': []}
        self.manifest.write_text(json.dumps(data), encoding='utf-8')
        rendered = run('render_report.py', self.manifest)
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        for path in rendered.stdout.splitlines():
            self.assertEqual(Path(path).parent, self.case)
        self.assertIn('SIGNATURE_FORGERY', (self.case / f'{slug_for(data["algorithm"]["name"])}_security_assessment_report_en.md').read_text())
        self.assertNotEqual(run('validate_manifest.py', self.manifest, '--final').returncode, 0)

    def test_structural_rejection_and_findings_embedded(self):
        data = json.loads(self.manifest.read_text())
        data['findings'] = [{
            'id': 'DESIGN-001', 'name': {'zh': '仅测试', 'en': 'Smoke only'}, 'severity': 'Low',
            **{key: {'zh': '仅测试', 'en': 'smoke only'} for key in
               ('description', 'detection_result', 'security_impact', 'fix_recommendation')},
            'reproduction': {'files': [{'path': 'demo.py', 'content': "print('TEST_ONLY')\n", 'language': 'python'}],
                             'entry_file': 'demo.py', 'command': 'python demo.py',
                             'expected_result': {'zh': '测试', 'en': 'test'},
                             'actual_result': {'zh': '测试', 'en': 'test'}, 'evidence_files': []}
        }]
        self.manifest.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        self.assertEqual(run('render_report.py', self.manifest).returncode, 0)
        self.assertIn("print('TEST_ONLY')", (self.case / f'{slug_for("SIKEp434")}_security_assessment_report_en.md').read_text())
        self.assertEqual(run('materialize_reproductions.py', self.manifest).returncode, 0)
        stable = run('run_stability_suite.py', '--command', 'python3 demo.py', '--workdir', self.case / 'repro/DESIGN-001',
                     '--output-dir', self.case / 'evidence/stability/DESIGN-001', '--runs', '3', '--expect', 'TEST_ONLY')
        self.assertEqual(stable.returncode, 0, stable.stderr)
        summary = json.loads((self.case / 'evidence/stability/DESIGN-001/summary.json').read_text())
        self.assertEqual(summary['successes'], 3)
        self.assertEqual(run('hash_evidence.py', self.case).returncode, 0)
        data['findings'][0]['reproduction']['files'][0]['path'] = '../escape.py'
        self.manifest.write_text(json.dumps(data), encoding='utf-8')
        self.assertNotEqual(run('render_report.py', self.manifest).returncode, 0)


if __name__ == '__main__':
    unittest.main()
