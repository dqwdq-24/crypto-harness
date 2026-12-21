#!/usr/bin/env python3
"""Project-local path helpers for the code-based skill.

All writable runtime state defaults under the active project directory.  The
skill package itself is treated as read-only runtime code.  Environment
variables or explicit CLI arguments may override the project/data/tool roots,
but no home-directory fallback is used.
"""
from __future__ import annotations

import os
from pathlib import Path

SKILL_ID = "code-based-cryptography-security-skill"


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _installed_project_root_from_skill() -> Path | None:
    """Infer project root when installed under .codex/.opencode project skills."""
    root = skill_root()
    parts = root.parts
    for marker in (".codex", ".opencode"):
        if marker in parts:
            idx = parts.index(marker)
            if idx > 0:
                return Path(*parts[:idx]).resolve()
    return None


def resolve_project_root(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("CODEBASED_PROJECT_ROOT")
    if env:
        return Path(env).expanduser().resolve()

    cwd = Path.cwd().resolve()
    root = skill_root().resolve()
    try:
        cwd.relative_to(root)
    except ValueError:
        return cwd

    inferred = _installed_project_root_from_skill()
    return inferred or cwd


def resolve_data_root(project_root: str | Path | None = None) -> Path:
    env = os.environ.get("CODEBASED_DATA_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    project = resolve_project_root(project_root)
    return (project / ".codebased").resolve()


def resolve_tool_root(project_root: str | Path | None = None, explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("CODEBASED_TOOL_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    return (resolve_data_root(project_root) / "tools").resolve()


def resolve_case_root(project_root: str | Path | None = None) -> Path:
    return (resolve_data_root(project_root) / "cases").resolve()


def default_case_dir(source: str | Path | None = None, project_root: str | Path | None = None) -> Path:
    name = "assessment"
    if source:
        src = Path(source)
        stem = src.stem if src.suffix else src.name
        if stem:
            safe = "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in stem).strip("-.")
            if safe:
                name = safe
    return (resolve_case_root(project_root) / name).resolve()
