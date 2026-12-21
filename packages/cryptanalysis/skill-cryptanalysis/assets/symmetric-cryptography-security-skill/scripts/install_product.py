#!/usr/bin/env python3
"""Install this skill into a project-local Codex or OpenCode location."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


SKILL_ID = "symmetric-cryptography-security-skill"


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def project_target(host: str, project_root: Path) -> Path:
    if host == "codex":
        return project_root / ".codex" / "skills" / SKILL_ID
    if host == "opencode":
        return project_root / ".opencode" / "skills" / SKILL_ID
    raise ValueError(f"unsupported host: {host}")


def resolve_host(product: str, deepseek_host: str | None) -> str:
    if product in {"codex", "opencode"}:
        return product
    if deepseek_host not in {"codex", "opencode"}:
        raise SystemExit("deepseek requires --host codex or --host opencode")
    return deepseek_host


def is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def ignore_names(_directory: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name in {"__pycache__", ".git", ".DS_Store"}
        or name.endswith((".pyc", ".pyo"))
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", choices=["codex", "opencode", "deepseek"])
    parser.add_argument("--host", choices=["codex", "opencode"], help="execution host for DeepSeek")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    host = resolve_host(args.product, args.host)
    source = skill_root().resolve()
    project = args.project_root.expanduser().resolve()
    target = project_target(host, project).resolve()
    if target == source or is_relative_to(target, source):
        raise SystemExit(f"refusing to install inside the source skill directory: {target}")

    print(f"source: {source}")
    print(f"host: {host}")
    print(f"project_root: {project}")
    if args.product == "deepseek":
        print("provider: DeepSeek (configure credentials in the host, not in this skill)")
    print(f"target: {target}")
    if args.dry_run:
        return 0
    if target.exists():
        if not args.force:
            raise SystemExit(f"target already exists: {target}; use --force to replace it")
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, ignore=ignore_names)
    if not (target / "SKILL.md").is_file():
        raise SystemExit("installation failed: SKILL.md is missing from target")
    print("installation: OK")
    print(f"next: start {host} and load skill id '{SKILL_ID}'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
