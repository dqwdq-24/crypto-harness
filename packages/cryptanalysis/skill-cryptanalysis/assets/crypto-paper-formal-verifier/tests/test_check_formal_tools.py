import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts" / "check_formal_tools.py"


@unittest.skipIf(os.name == "nt", "executable-script discovery test requires POSIX")
class ToolDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "bin").mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def make_tool(self, name, body):
        path = self.root / "bin" / name
        path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        path.chmod(0o755)

    def run_check(self):
        proc = subprocess.run([sys.executable, str(CHECK), "--root", str(self.root), "--timeout", "2"], capture_output=True, text=True, check=True)
        return json.loads(proc.stdout)

    def test_cli_root_is_used(self):
        self.make_tool("rocq", "echo 'The Rocq Prover, version 9.9'")
        item = self.run_check()["tools"]["rocq"]
        self.assertTrue(item["installed"])
        self.assertTrue(item["runnable"])
        self.assertEqual(item["version"], "9.9")
        self.assertEqual(item["discovery_source"], "cli")

    def test_nonzero_output_is_not_a_version(self):
        self.make_tool("proverif", "echo 'fake version error'; exit 1")
        item = self.run_check()["tools"]["proverif"]
        self.assertTrue(item["installed"])
        self.assertFalse(item["runnable"])
        self.assertIsNone(item["version"])


if __name__ == "__main__":
    unittest.main()
