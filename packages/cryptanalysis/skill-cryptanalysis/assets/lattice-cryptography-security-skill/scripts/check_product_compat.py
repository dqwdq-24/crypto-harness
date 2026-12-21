#!/usr/bin/env python3
"""Check packaging compatibility for Codex, OpenCode, and DeepSeek-hosted modes."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SKILL_ID = "attice-cryptography-security-skill"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def root() -> Path:
    return Path(__file__).resolve().parent.parent


def read_frontmatter(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md is missing YAML frontmatter")
    data: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"unsupported frontmatter line: {line}")
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip()
    raise ValueError("SKILL.md frontmatter is not closed")


def add(checks: list[dict[str, object]], name: str, ok: bool, detail: str) -> None:
    checks.append({"check": name, "ok": ok, "detail": detail})


def main() -> int:
    skill_root = root()
    checks: list[dict[str, object]] = []

    skill_files = [p for p in skill_root.rglob("*") if p.is_file() and p.name.lower() == "skill.md"]
    add(checks, "single_skill_entrypoint", len(skill_files) == 1, f"found {len(skill_files)} SKILL.md file(s)")

    main_skill = skill_root / "SKILL.md"
    try:
        fm = read_frontmatter(main_skill)
    except Exception as exc:
        fm = {}
        add(checks, "frontmatter_parse", False, str(exc))
    else:
        add(checks, "frontmatter_parse", True, "frontmatter parsed")

    name = fm.get("name", "")
    description = fm.get("description", "")
    add(checks, "skill_name", name == SKILL_ID, f"name={name!r}")
    add(checks, "portable_name_format", bool(NAME_RE.fullmatch(name)), "lowercase kebab-case")
    add(checks, "directory_matches_name", skill_root.name == name, f"directory={skill_root.name!r}")
    add(checks, "description_present", 1 <= len(description) <= 1024, f"description_length={len(description)}")
    add(checks, "portable_frontmatter", set(fm) == {"name", "description"}, f"keys={sorted(fm)}")

    required = [
        "integrations/codex/README.md",
        "integrations/opencode/README.md",
        "integrations/opencode/agents/attice-security.md",
        "integrations/opencode/commands/attice-assess.md",
        "integrations/deepseek/README.md",
        "integrations/compatibility-matrix.md",
        "scripts/install_product.py",
        "scripts/validate_manifest.py",
        "scripts/run_stability_suite.py",
        "scripts/hash_evidence.py",
    ]
    missing = [rel for rel in required if not (skill_root / rel).is_file()]
    add(checks, "adapter_files", not missing, "missing=" + (", ".join(missing) if missing else "none"))

    core_paths = [skill_root / "scripts", skill_root / "references", skill_root / "assets"]
    forbidden_hits: list[str] = []
    for base in core_paths:
        files = [base] if base.is_file() else [p for p in base.rglob("*") if p.is_file()]
        for path in files:
            if path.resolve() == Path(__file__).resolve():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "/mnt/data" in text:
                forbidden_hits.append(str(path.relative_to(skill_root)))
    add(checks, "no_platform_temp_path_in_core", not forbidden_hits, "hits=" + (", ".join(forbidden_hits) if forbidden_hits else "none"))

    script_forbidden: list[str] = []
    forbidden_code_tokens = ["Path.home(", "apt-get", "brew install", "/data2", "~/.cache"]
    for path in (skill_root / "scripts").rglob("*.py"):
        if path.resolve() == Path(__file__).resolve():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hits = [token for token in forbidden_code_tokens if token in text]
        if hits:
            script_forbidden.append(f"{path.relative_to(skill_root)}:{','.join(hits)}")
    add(checks, "project_local_runtime_code", not script_forbidden, "hits=" + ("; ".join(script_forbidden) if script_forbidden else "none"))

    result = {
        "skill": SKILL_ID,
        "codex": all(c["ok"] for c in checks if c["check"] in {
            "single_skill_entrypoint", "frontmatter_parse", "skill_name", "portable_name_format",
            "directory_matches_name", "description_present", "portable_frontmatter", "adapter_files",
            "no_platform_temp_path_in_core", "project_local_runtime_code"
        }),
        "opencode": all(c["ok"] for c in checks if c["check"] in {
            "single_skill_entrypoint", "frontmatter_parse", "skill_name", "portable_name_format",
            "directory_matches_name", "description_present", "portable_frontmatter", "adapter_files",
            "no_platform_temp_path_in_core", "project_local_runtime_code"
        }),
        "deepseek_via_codex_or_opencode": all(c["ok"] for c in checks),
        "checks": checks,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
