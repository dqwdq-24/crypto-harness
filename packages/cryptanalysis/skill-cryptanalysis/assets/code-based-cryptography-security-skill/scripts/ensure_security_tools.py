#!/usr/bin/env python3
"""Record readiness of code-based tools; prepare pinned Python estimator only on request."""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from runtime_paths import resolve_project_root, resolve_tool_root
from tool_registry import CAPABILITY_REQUIREMENTS, TOOL_SPECS, PINNED_ESTIMATOR_VERSION

ESTIMATOR_VERSION = PINNED_ESTIMATOR_VERSION


def run(argv, timeout=60):
    started = time.monotonic()
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
        return {"command": argv, "exit_code": result.returncode, "runtime_seconds": round(time.monotonic() - started, 3), "output": (result.stdout + result.stderr)[-12000:]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": argv, "exit_code": 124 if isinstance(exc, subprocess.TimeoutExpired) else 127, "runtime_seconds": round(time.monotonic() - started, 3), "output": str(exc)}


def module_state(spec, root):
    py_candidates = [root / "venv" / "bin" / "python", Path(sys.executable)]
    distribution = spec.get("distribution", spec["python_module"])
    for py in py_candidates:
        if not py.is_file():
            continue
        code = f"import {spec['python_module']}; import importlib.metadata as m; print(m.version('{distribution}'))"
        result = run([str(py), "-c", code], timeout=30)
        if result["exit_code"] == 0:
            version = result["output"].strip().splitlines()[-1]
            pinned = distribution != "cryptographic-estimators" or version == ESTIMATOR_VERSION
            return {"installed": True, "runnable": pinned, "executable": str(py), "version": version, "diagnostic": None if pinned else f"expected pinned version {ESTIMATOR_VERSION}"}
    return {"installed": False, "runnable": False, "executable": None, "version": None}


def discover(tool_id, root):
    spec = TOOL_SPECS[tool_id]
    if spec.get("python_module"):
        return module_state(spec, root)
    search_path = str(root / "bin") + os.pathsep + os.environ.get("PATH", "")
    executable = next((shutil.which(name, path=search_path) for name in spec.get("candidates", []) if shutil.which(name, path=search_path)), None)
    if not executable:
        return {"installed": False, "runnable": False, "executable": None, "version": None}
    result = run([executable] + spec.get("version_args", []), timeout=30)
    return {"installed": True, "runnable": result["exit_code"] == 0 or tool_id == "afl-fuzz", "executable": executable, "version": (result["output"].strip().splitlines() or ["unknown"])[0][:300]}


def prepare_estimator(root):
    venv = root / "venv"
    py = venv / "bin" / "python"
    records = []
    if not py.is_file():
        root.mkdir(parents=True, exist_ok=True)
        records.append(run([sys.executable, "-m", "venv", str(venv)], timeout=300))
        if records[-1]["exit_code"]:
            return records
    records.append(run([str(py), "-m", "pip", "install", "--no-cache-dir", f"cryptographic-estimators=={ESTIMATOR_VERSION}"], timeout=1800))
    if records[-1]["exit_code"] == 0:
        records.append(run([str(py), "-m", "pip", "freeze"], timeout=60))
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", required=True)
    ap.add_argument("--project-root")
    ap.add_argument("--tool-root")
    ap.add_argument("--profile", choices=sorted(CAPABILITY_REQUIREMENTS), default="code-kem")
    ap.add_argument("--proof-claimed", action="store_true")
    ap.add_argument("--code", action="store_true")
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--no-install", action="store_true")
    ap.add_argument("--manifest")
    ap.add_argument("--output")
    args = ap.parse_args()
    if args.prepare and (args.no_install or os.environ.get("CODEBASED_PREPARATION_STAGE") != "1"):
        ap.error("--prepare requires a separate CODEBASED_PREPARATION_STAGE=1 run")
    project = resolve_project_root(args.project_root)
    case = Path(args.case_dir).resolve()
    tool_root = resolve_tool_root(project, args.tool_root)
    evidence = case / "evidence" / "tooling"
    evidence.mkdir(parents=True, exist_ok=True)
    attempts = []
    if args.prepare and not discover("cryptographic-estimators", tool_root)["runnable"]:
        attempts = prepare_estimator(tool_root)
    requirements = CAPABILITY_REQUIREMENTS[args.profile]
    capabilities = {}
    tools = {}
    for capability, requirement in requirements.items():
        required = bool(requirement.get("required") or (args.proof_claimed and requirement.get("required_if_proof_claimed")) or (args.code and requirement.get("required_if_code")))
        if not required:
            continue
        choices = requirement["one_of"]
        states = {tool: discover(tool, tool_root) for tool in choices}
        tools.update(states)
        matched = next((tool for tool in choices if states[tool]["runnable"]), None)
        capabilities[capability] = {"required": True, "status": "AVAILABLE" if matched else "BLOCKED", "satisfied_by": matched, "alternatives": choices}
    result = {"policy": "PREPARED_TOOLS_REQUIRED", "mode": "prepare" if args.prepare else "check", "profile": args.profile, "project_root": str(project), "tool_root": str(tool_root), "capabilities": capabilities, "tools": tools, "attempts": attempts, "environment": {"platform": platform.platform(), "python": sys.version}}
    output = Path(args.output).resolve() if args.output else evidence / "tool_installation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    blocked = any(rec["status"] == "BLOCKED" for rec in capabilities.values())
    if args.manifest:
        manifest_path = Path(args.manifest).resolve()
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        tx = data.setdefault("tool_execution", {})
        tx["policy"] = "PREPARED_TOOLS_REQUIRED"
        tx["runtime_scope"] = "SANDBOX_PROJECT_LOCAL" if tool_root == project / ".codebased" / "tools" else "SHARED_PREPARED_ROOT"
        try:
            relative_output = output.relative_to(case).as_posix()
        except ValueError:
            relative_output = str(output)
        tx["installation"] = {"status": "BLOCKED" if blocked else "CONFIRMED", "evidence_files": [relative_output], "tool_root": str(tool_root)}
        cap_records = tx.setdefault("capabilities", {})
        for capability, requirement in requirements.items():
            record = cap_records.setdefault(capability, {"runs": []})
            required = capability in capabilities
            record["required"] = required
            if record.get("status") != "CONFIRMED":
                record["status"] = capabilities[capability]["status"] if required else "NOT_APPLICABLE"
        data.setdefault("algorithm", {})["proof_claimed"] = args.proof_claimed
        data["algorithm"]["has_implementation"] = args.code
        manifest_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output)
    return 2 if blocked else 0


import sys as _deployment_sys
if '--prepare' in _deployment_sys.argv:
    raise SystemExit('OFFLINE_RUNTIME: image already prepared; do not install tools')

if __name__ == "__main__":
    raise SystemExit(main())
