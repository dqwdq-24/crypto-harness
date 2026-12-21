#!/usr/bin/env python3
"""Discover formal-security tools without relying on an interactive-shell PATH."""

import tempfile
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from tool_registry import TOOL_SPECS

DEFAULT_ROOTS = [Path("/data2") / (os.environ.get("USER") or Path.home().name) / "formal-tools"]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", action="append", default=[])
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--timeout", type=float, default=20.0)
    return parser.parse_args()


def candidate_roots(cli_roots):
    entries = [(Path(value).expanduser(), "cli") for value in cli_roots]
    env_root = os.environ.get("FORMAL_TOOLS_ROOT")
    if env_root:
        entries.append((Path(env_root).expanduser(), "environment"))
    entries.extend((root, "deployment-default") for root in DEFAULT_ROOTS)
    entries.append((Path.home() / ".local" / "bin", "user-bin"))
    normalized = []
    seen = set()
    for root, source in entries:
        bin_dirs = [root] if root.name == "bin" else [root / "bin", root / "envs" / "sage" / "bin"]
        for bin_dir in bin_dirs:
            key = str(bin_dir)
            if key not in seen:
                seen.add(key)
                normalized.append((bin_dir, source))
    return normalized


def discover(candidates, roots):
    for bin_dir, source in roots:
        for candidate in candidates:
            path = bin_dir / candidate
            if path.is_file() and os.access(path, os.X_OK):
                return str(path.resolve()), source
    for candidate in candidates:
        path = shutil.which(candidate)
        if path:
            return str(Path(path).resolve()), "PATH"
    return None, None


def run_command(argv, timeout, input_text=None):
    try:
        proc = subprocess.run(argv, input=input_text, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, check=False)
        return proc.returncode, (proc.stdout or "").strip()
    except Exception as exc:
        return None, "%s: %s" % (type(exc).__name__, exc)


def fallback_version(tool_id, executable, timeout):
    resolved = Path(executable).resolve()
    if tool_id == "easycrypt":
        manifest = Path(os.environ.get("PQAGENT_ROOT") or "/opt/pqagent") / "source-manifest.json"
        try:
            release = json.loads(manifest.read_text())
            return "dev@" + release["easycrypt_commit"], "release-manifest"
        except (OSError, ValueError, KeyError) as exc:
            print(
                f"PQAgent source manifest is unavailable at {manifest} ({exc}); "
                "falling back to installed source history. Set PQAGENT_ROOT if the toolchain lives elsewhere.",
                file=sys.stderr,
            )
        candidates = []
        for parent in resolved.parents:
            candidates.extend([parent / ".opam-switch" / "sources" / "easycrypt", parent / "opam" / "formal" / ".opam-switch" / "sources" / "easycrypt"])
        for source in candidates:
            if (source / ".git").is_dir():
                rc, output = run_command(["git", "-C", str(source), "rev-parse", "--short=12", "HEAD"], timeout)
                if rc == 0 and output:
                    return "dev@" + output.splitlines()[0], "git-source"
    if tool_id == "qrhl":
        text = str(resolved)
        try:
            if resolved.is_file() and resolved.stat().st_size < 65536:
                text += "\n" + resolved.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass
        match = re.search(r"qrhl-([0-9][A-Za-z0-9_.-]*)", text)
        if match:
            return match.group(1), "installation-path"
    if tool_id == "maude":
        rc, output = run_command([executable], timeout, "quit\n")
        match = re.search(r"Maude\s+([0-9]+(?:\.[0-9]+)*)", output)
        if rc == 0 and match:
            return match.group(1), "command"
    return None, None


def get_version(tool_id, spec, executable, timeout):
    rc, output = run_command([executable] + spec["version_args"], timeout)
    if rc == 0:
        pattern = spec.get("version_pattern")
        if pattern:
            match = re.search(pattern, output, re.IGNORECASE)
            if match:
                return match.group(1).strip(), "command", None, True
        elif tool_id not in {"easycrypt", "qrhl"} and output:
            return output.splitlines()[0][:300], "command", None, True
    version, source = fallback_version(tool_id, executable, timeout)
    if version:
        return version, source, None, rc == 0
    diagnostic = output.splitlines()[0][:300] if output else "version unavailable"
    return None, None, diagnostic, rc == 0


def smoke_command(tool_id, executable):
    smoke = Path(__file__).resolve().parent.parent / "examples" / "smoke"
    return {
        "easycrypt": ([executable, "compile", str(smoke / "Smoke.ec")], None),
        "rocq": ([executable, "compile", str(smoke / "Smoke.v")], None),
        "tamarin": ([executable, str(smoke / "Smoke.spthy")], "All wellformedness checks were successful"),
        "proverif": ([executable, str(smoke / "smoke.pv")], "RESULT not attacker(s[]) is true"),
        "isabelle": ([executable, "build", "-n", "HOL"], None),
        "qrhl": ([executable, "--nobuild", str(smoke / "smoke.qrhl")], "All proofs processed successfully"),
    }.get(tool_id)


def run_smoke(tool_id, executable, timeout):
    smoke_copy = tempfile.TemporaryDirectory(prefix="pqagent-formal-smoke-")
    source_smoke = Path(__file__).resolve().parent.parent / "examples" / "smoke"
    shutil.copytree(source_smoke, smoke_copy.name, dirs_exist_ok=True)
    entry = smoke_command(tool_id, executable)
    if not entry:
        return None, "no bundled capability test"
    argv, expected = entry
    argv = [str(Path(smoke_copy.name) / Path(a).name) if a.startswith(str(source_smoke)) else a for a in argv]
    if any(arg.endswith((".ec", ".v", ".spthy", ".pv", ".qrhl")) and not Path(arg).is_file() for arg in argv):
        return False, "bundled smoke input missing"
    rc, output = run_command(argv, timeout)
    if rc != 0:
        return False, (output.splitlines()[-1] if output else "nonzero exit")[:300]
    if expected and expected not in output:
        return False, "expected result marker not found"
    return True, "capability test passed"


def main():
    args = parse_args()
    roots = candidate_roots(args.root)
    result = {"search_roots": [{"path": str(path), "source": source} for path, source in roots], "tools": {}}
    for tool_id, spec in TOOL_SPECS.items():
        executable, discovery_source = discover(spec["candidates"], roots)
        item = {"group": spec["group"], "installed": bool(executable), "runnable": False, "configured": None, "executable": executable, "discovery_source": discovery_source, "version": None, "version_source": None, "diagnostic": None}
        if executable:
            version, version_source, diagnostic, runnable = get_version(tool_id, spec, executable, args.timeout)
            item.update({"runnable": runnable, "version": version, "version_source": version_source, "diagnostic": diagnostic})
            if args.smoke:
                item["configured"], item["smoke_diagnostic"] = run_smoke(tool_id, executable, args.timeout)
        result["tools"][tool_id] = item
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
