"""Self-contained smoke and path-safety tests; not cryptanalytic evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


def invoke(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          text=True, capture_output=True)


class ToolchainTests(unittest.TestCase):
    def test_project_local_install_does_not_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            installed = invoke('install_product.py', '--project-root', root, '--product', 'codex')
            self.assertEqual(installed.returncode, 0, installed.stderr)
            self.assertTrue((root / '.codex/skills/uov-security-assessment-skill/SKILL.md').is_file())
            self.assertNotEqual(invoke('install_product.py', '--project-root', root, '--product', 'codex').returncode, 0)
            (root / '.opencode').symlink_to(root.parent)
            self.assertNotEqual(invoke('install_product.py', '--project-root', root, '--product', 'opencode').returncode, 0)

    def test_initialize_preserve_and_draft_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'source.txt'
            src.write_text('fake fixture, not UOV evidence', encoding='utf-8')
            p = invoke('init_assessment.py', '--source', src, '--project-root', root,
                       '--algorithm-name', 'UOV-Test')
            self.assertEqual(p.returncode, 0, p.stderr)
            case = Path(p.stdout.strip())
            self.assertEqual(json.loads((case / 'assessment_manifest.json').read_text())['algorithm']['name'], 'UOV-Test')
            inventory = invoke('inventory_source.py', src, '--case-dir', case)
            self.assertEqual(inventory.returncode, 0, inventory.stderr)
            self.assertEqual(len(json.loads((case / 'evidence/design/source_inventory.json').read_text())['files']), 1)
            self.assertNotEqual(invoke('init_assessment.py', '--source', src, '--project-root', root).returncode, 0)
            draft = invoke('render_report.py', case / 'assessment_manifest.json', '--output-dir', case)
            self.assertEqual(draft.returncode, 0, draft.stderr)
            en_reports = list(case.glob('security_assessment_report_UOV-Test-*_en.md'))
            zh_reports = list(case.glob('security_assessment_report_UOV-Test-*_zh.md'))
            self.assertEqual((len(en_reports), len(zh_reports)), (1, 1))
            self.assertIn('DRAFT', en_reports[0].read_text())
            self.assertIn('待验证', zh_reports[0].read_text())

    def test_blank_algorithm_name_rejected_without_creating_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'source.txt'
            src.write_text('synthetic fixture, not algorithm evidence', encoding='utf-8')
            response = invoke('init_assessment.py', '--source', src, '--project-root', root,
                              '--algorithm-name', '  ')
            self.assertNotEqual(response.returncode, 0)
            self.assertFalse((root / '.uov').exists())

    def test_bad_source_does_not_leave_half_initialized_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'bad-source'
            src.mkdir()
            (src / 'outside').symlink_to('/not-under-source')
            self.assertNotEqual(invoke('init_assessment.py', '--source', src, '--project-root', root).returncode, 0)
            self.assertFalse((root / '.uov/cases/bad-source').exists())

    def test_hash_evidence_refuses_linked_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / 'case'
            case.mkdir()
            (case / 'evidence').symlink_to(Path(tmp))
            self.assertNotEqual(invoke('hash_evidence.py', case).returncode, 0)
            self.assertFalse((case / 'evidence_hashes.json').exists())

    def test_repeat_hash_and_materialization_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'source.txt'
            src.write_text('fixture')
            p = invoke('init_assessment.py', '--source', src, '--project-root', root)
            self.assertEqual(p.returncode, 0, p.stderr)
            case = Path(p.stdout.strip())
            work = case / 'repro' / 'DESIGN-001'
            work.mkdir()
            (work / 'demo.py').write_text('import os\nprint("PASS", os.environ["UOV_SEED"])\n')
            (case / 'tools/attack.sage').write_text('print("case-local estimator input")\n')
            run = invoke('run_stability_suite.py', '--command', 'python3 demo.py', '--workdir', work,
                         '--runs', '3', '--kind', 'deterministic', '--expect', 'PASS',
                         '--output-dir', case / 'evidence' / 'stability' / 'DESIGN-001')
            self.assertEqual(run.returncode, 0, run.stderr)
            summary = json.loads((case / 'evidence/stability/DESIGN-001/summary.json').read_text())
            self.assertEqual(summary['successes'], 3)
            self.assertEqual(len({r['seed'] for r in summary['run_records']}), 3)
            self.assertNotEqual(invoke('run_stability_suite.py', '--command', 'python3 demo.py',
                                       '--workdir', work, '--runs', '3', '--kind', 'deterministic',
                                       '--expect', 'PASS', '--output-dir', case / 'evidence/stability/DESIGN-001').returncode, 0)
            self.assertEqual(invoke('hash_evidence.py', case).returncode, 0)
            hashes = json.loads((case / 'evidence_hashes.json').read_text())
            self.assertIn('evidence/stability/DESIGN-001/run-0000.log', hashes)
            self.assertIn('repro/DESIGN-001/demo.py', hashes)
            self.assertIn('tools/attack.sage', hashes)
            manifest = case / 'assessment_manifest.json'
            data = json.loads(manifest.read_text())
            data['findings'] = [{'id': 'DESIGN-001', 'reproduction': {'files': [
                {'path': '../escape.py', 'content': 'print(1)'}]}}]
            manifest.write_text(json.dumps(data))
            self.assertNotEqual(invoke('materialize_reproductions.py', manifest).returncode, 0)
            self.assertFalse((case / 'repro/escape.py').exists())


if __name__ == '__main__':
    unittest.main()
