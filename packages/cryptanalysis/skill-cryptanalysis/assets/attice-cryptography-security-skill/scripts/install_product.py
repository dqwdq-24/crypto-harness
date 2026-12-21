#!/usr/bin/env python3
"""Install this skill into a project-local Codex/OpenCode sandbox location."""
from __future__ import annotations
import argparse, shutil, sys
from pathlib import Path

SKILL_ID = "attice-cryptography-security-skill"


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def project_target(host: str, project_root: Path) -> Path:
    if host == "codex": return project_root / ".codex" / "skills" / SKILL_ID
    if host == "opencode": return project_root / ".opencode" / "skills" / SKILL_ID
    raise ValueError(f"unsupported host: {host}")


def resolve_host(product: str, deepseek_host: str | None) -> str:
    if product in {"codex", "opencode"}: return product
    if product == "deepseek":
        if deepseek_host not in {"codex", "opencode"}: raise SystemExit("deepseek requires --host codex or --host opencode")
        return deepseek_host
    raise SystemExit(f"unsupported product: {product}")


def is_relative_to(path: Path, base: Path) -> bool:
    try: path.relative_to(base); return True
    except ValueError: return False


def ignore_names(directory: str, names: list[str]) -> set[str]:
    ignored=set()
    for name in names:
        if name in {"__pycache__", ".git", ".DS_Store"} or name.endswith((".pyc", ".pyo")): ignored.add(name)
    return ignored


def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("product",choices=["codex","opencode","deepseek"])
    parser.add_argument("--host",choices=["codex","opencode"],help="execution host for DeepSeek")
    parser.add_argument("--project-root",type=Path,default=Path.cwd(),help="sandbox project root; defaults to current directory")
    parser.add_argument("--force",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    host=resolve_host(args.product,args.host); src=skill_root().resolve(); project_root=args.project_root.expanduser().resolve(); dst=project_target(host,project_root).resolve()
    if dst==src or is_relative_to(dst,src): raise SystemExit(f"refusing to install inside the source skill directory: {dst}")
    print(f"source: {src}"); print(f"host: {host}"); print(f"project_root: {project_root}")
    if args.product=="deepseek": print("provider: DeepSeek (configure credentials/model in the host product, not in this skill)")
    print(f"target: {dst}")
    if args.dry_run: return 0
    if dst.exists():
        if not args.force: raise SystemExit(f"target already exists: {dst}; use --force to replace this exact skill directory")
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True,exist_ok=True); shutil.copytree(src,dst,ignore=ignore_names)
    if not (dst/"SKILL.md").is_file(): raise SystemExit("installation failed: SKILL.md missing from target")
    print("installation: OK")
    print(f"next: start {host} and load skill id '{SKILL_ID}'")
    return 0

if __name__=="__main__": sys.exit(main())
