#!/usr/bin/env python3
"""Inventory project-local pinned hash-analysis tool; logs are NOT execution evidence.

Run this after intake. No global/user-home installation, apt, sudo, or curl-to-shell.
The available fallback is local conda/micromamba (and local opam for EasyCrypt).
Unavailable installers or failed downloads remain BLOCKED/PENDING for coverage.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


TOOLS = {'sage': 'sagemath=10.6', 'cppcheck': 'cppcheck', 'clang': 'clang',
         'valgrind': 'valgrind', 'afl-fuzz': 'aflplusplus'}


def execute(argv, log, env, timeout):
    try:
        proc = subprocess.run(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, timeout=timeout)
        output, code = proc.stdout, proc.returncode
    except subprocess.TimeoutExpired as exc:
        output, code = (exc.stdout or b'') + b'\nTOOL_INSTALL_TIMEOUT\n', 124
    except OSError as exc:
        output, code = repr(exc).encode(), 127
    log.write_bytes(output)
    return {'command': argv, 'exit_code': code, 'log': str(log),
            'log_sha256': hashlib.sha256(output).hexdigest()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project-root', required=True)
    ap.add_argument('--case-dir', required=True)
    ap.add_argument('--proof-claimed', action='store_true')
    ap.add_argument('--code', action='store_true')
    ap.add_argument('--hash-analyzer', help='External hash security-analysis executable (version pin in manifest)')
    ap.add_argument('--timeout', type=int, default=1200)
    args = ap.parse_args()
    root = Path(args.project_root).resolve(strict=True)
    case = Path(args.case_dir).resolve(strict=True)
    if not case.is_relative_to(root) or not (case / 'assessment_manifest.json').is_file():
        ap.error('case must be initialized inside project root')
    if args.timeout <= 0:
        ap.error('timeout must be positive')
    tools_root = root / '.hash-pq/tools'
    if tools_root.is_symlink() or not tools_root.resolve().is_relative_to(root):
        ap.error('project-local tools directory must not be a symlink or escape project')
    tools_root.mkdir(parents=True, exist_ok=True)
    for item in ('home', 'cache', 'conda-pkgs', 'opam', 'pip-cache', 'conda'):
        candidate = tools_root / item
        if candidate.is_symlink() or not candidate.resolve().is_relative_to(tools_root.resolve()):
            ap.error(f'local installer path must not escape project: {candidate}')
    folder = case / 'evidence/tooling'
    if folder.is_symlink() or not folder.resolve().is_relative_to(case):
        ap.error('installation evidence destination must stay inside case')
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / 'installation.json').exists():
        ap.error('installation.json already exists; preserve attempts and use a new case snapshot')
    env = os.environ.copy()
    env['HOME'] = str(tools_root / 'home')
    env['XDG_CACHE_HOME'] = str(tools_root / 'cache')
    env['CONDA_PKGS_DIRS'] = str(tools_root / 'conda-pkgs')
    env['OPAMROOT'] = str(tools_root / 'opam')
    env['PIP_CACHE_DIR'] = str(tools_root / 'pip-cache')
    (tools_root / 'home').mkdir(exist_ok=True)
    pin = json.loads((case / 'assessment_manifest.json').read_text(encoding='utf-8')).get('external_hash_security_tool', {})
    requirements = ['hash-security-analyzer'] + (['easycrypt'] if args.proof_claimed else []) + (
        ['clang', 'cppcheck', 'valgrind', 'afl-fuzz'] if args.code else [])
    conda = None  # deployment: offline, never acquire tools
    opam = None  # deployment: offline, never acquire tools
    records = []
    bin_dir = tools_root / 'conda/bin'
    env['PATH'] = str(bin_dir) + os.pathsep + env.get('PATH', '')
    for idx, name in enumerate(requirements):
        found = (str(Path(args.hash_analyzer).resolve(strict=True)) if name == 'hash-security-analyzer' and args.hash_analyzer else
                 shutil.which(name, path=env['PATH']) if name != 'hash-security-analyzer' else None)
        if name == 'hash-security-analyzer' and found and (not Path(found).is_file() or not os.access(found, os.X_OK)):
            ap.error('--hash-analyzer must name an existing executable file')
        attempts = []
        if not found and name in TOOLS and conda:
            prefix = tools_root / 'conda'
            action = 'install' if (prefix / 'conda-meta').is_dir() else 'create'
            argv = [conda, action, '-y', '-p', str(prefix), '-c', 'conda-forge', TOOLS[name]]
            log = folder / f'{idx:02d}-{name}-conda.log'
            attempts.append(execute(argv, log, env, args.timeout))
            found = shutil.which(name, path=env['PATH'])
        if not found and name == 'easycrypt' and opam:
            opamroot = tools_root / 'opam'
            if not (opamroot / 'config').is_file():
                log = folder / f'{idx:02d}-opam-init.log'
                attempts.append(execute([opam, '--root', str(opamroot), 'init', '-y', '--no-setup', '--disable-sandboxing'],
                                        log, env, args.timeout))
            log = folder / f'{idx:02d}-easycrypt-opam.log'
            attempts.append(execute([opam, '--root', str(opamroot), 'install', '-y', 'easycrypt'], log, env, args.timeout))
            found = shutil.which('easycrypt', path=str(opamroot / 'default/bin') + os.pathsep + env['PATH'])
        version = ''
        if found:
            result = execute([found, '--version'], folder / f'{idx:02d}-{name}-version.log', env, 30)
            attempts.append(result)
            if result['exit_code'] == 0:
                version = Path(result['log']).read_text(encoding='utf-8', errors='replace')[:1000]
        pinned = pin.get('version', '') if name == 'hash-security-analyzer' else ''
        verified = bool(found and version and pinned and pinned in version) if name == 'hash-security-analyzer' else bool(found)
        records.append({'name': (pin.get('name') or name) if name == 'hash-security-analyzer' else name,
                        'pinned_version': pinned, 'status': 'AVAILABLE' if verified else 'BLOCKED',
                        'executable': found or None, 'version_output': version, 'attempts': attempts,
                        'installers': {'conda_or_mamba': conda, 'opam': opam}})
    manifest = {'time': datetime.now(timezone.utc).isoformat(), 'project': str(root),
                'tools_root': str(tools_root), 'warning': 'AVAILABLE is not executed assessment coverage',
                'tools': records}
    target = folder / 'installation.json'
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(target)
    if any(r['status'] == 'BLOCKED' for r in records):
        raise SystemExit('one or more tools unavailable after project-local attempts; coverage remains PENDING')


if __name__ == '__main__':
    main()
