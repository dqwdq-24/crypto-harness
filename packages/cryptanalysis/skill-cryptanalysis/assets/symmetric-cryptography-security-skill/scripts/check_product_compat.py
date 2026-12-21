#!/usr/bin/env python3
"""Check that the package is portable to Codex, OpenCode, and DeepSeek hosts."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


SKILL_ID = "symmetric-cryptography-security-skill"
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
        data[key.strip()] = value.strip().strip('"')
    raise ValueError("SKILL.md frontmatter is not closed")


def add(checks: list[dict[str, object]], name: str, ok: bool, detail: str) -> None:
    checks.append({"check": name, "ok": ok, "detail": detail})


def main() -> int:
    package = root()
    checks: list[dict[str, object]] = []
    entrypoints = [p for p in package.rglob("SKILL.md") if p.is_file()]
    add(checks, "single_skill_entrypoint", len(entrypoints) == 1, f"found {len(entrypoints)} SKILL.md file(s)")

    main_skill = package / "SKILL.md"
    try:
        frontmatter = read_frontmatter(main_skill)
    except (OSError, ValueError) as exc:
        frontmatter = {}
        add(checks, "frontmatter_parse", False, str(exc))
    else:
        add(checks, "frontmatter_parse", True, "frontmatter parsed")

    name = frontmatter.get("name", "")
    description = frontmatter.get("description", "")
    add(checks, "skill_name", name == SKILL_ID, f"name={name!r}")
    add(checks, "portable_name_format", bool(NAME_RE.fullmatch(name)), "lowercase kebab-case")
    add(checks, "directory_matches_name", package.name == name, f"directory={package.name!r}")
    add(checks, "description_present", 1 <= len(description) <= 1024, f"description_length={len(description)}")
    add(checks, "portable_frontmatter", set(frontmatter) == {"name", "description"}, f"keys={sorted(frontmatter)}")

    required = [
        "integrations/README.md",
        "integrations/compatibility-matrix.md",
        "integrations/codex/README.md",
        "integrations/opencode/README.md",
        "integrations/opencode/agents/symmetric-cryptography-security.md",
        "integrations/opencode/commands/symmetric-cryptography-assess.md",
        "integrations/deepseek/README.md",
        "scripts/install_product.py",
        "scripts/check_product_compat.py",
    ]
    missing = [rel for rel in required if not (package / rel).is_file()]
    add(checks, "adapter_files", not missing, "missing=" + (", ".join(missing) if missing else "none"))

    forbidden_hits: list[str] = []
    for base in (package / "scripts", package / "references", package / "integrations"):
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if path.resolve() == Path(__file__).resolve():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "/mnt/data" in text or "/home/nss-d/.codex" in text:
                forbidden_hits.append(str(path.relative_to(package)))
    add(checks, "no_fixed_host_path", not forbidden_hits, "hits=" + (", ".join(forbidden_hits) if forbidden_hits else "none"))

    result = {
        "skill": SKILL_ID,
        "codex": all(c["ok"] for c in checks),
        "opencode": all(c["ok"] for c in checks),
        "deepseek_via_codex_or_opencode": all(c["ok"] for c in checks),
        "checks": checks,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
