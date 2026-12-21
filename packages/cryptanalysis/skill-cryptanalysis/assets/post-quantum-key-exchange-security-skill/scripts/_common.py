"""Project-local, dependency-free helpers for post-quantum key-exchange cases."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROUTES = ("KEM", "AKE", "HYBRID_KEM", "HYBRID_AKE")
TRACKS = {"KEM": ("KEY_RECOVERY", "CHALLENGE_ATTACK", "SECURITY_STRENGTH"),
          "HYBRID_KEM": ("KEY_RECOVERY", "CHALLENGE_ATTACK", "SECURITY_STRENGTH"),
          "AKE": ("SESSION_KEY_RECOVERY", "SESSION_ATTACK", "SECURITY_STRENGTH"),
          "HYBRID_AKE": ("SESSION_KEY_RECOVERY", "SESSION_ATTACK", "SECURITY_STRENGTH")}
KEM_ROUTES = ("KEM", "HYBRID_KEM")
AKE_ROUTES = ("AKE", "HYBRID_AKE")
MIN_RUNS = {"deterministic": 3, "stochastic": 30, "estimator": 2, "formal": 2,
            "side_channel": 5, "fuzzing": 3}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def case_file(case: Path, relative: str, *, must_exist: bool = True) -> Path:
    """Allow case-local regular files only; reject links and traversal at each step."""
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("evidence path must be a case-relative POSIX file path")
    rel = Path(relative)
    if rel.is_absolute() or any(p in ("", ".", "..") for p in relative.split("/")):
        raise ValueError("absolute or traversing evidence path")
    base = case.resolve(strict=True)
    current = base
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink in evidence path")
    result = current.resolve(strict=must_exist)
    if not result.is_relative_to(base):
        raise ValueError("evidence path escapes case")
    if must_exist and not result.is_file():
        raise ValueError("evidence is not a regular file")
    return result


def check_evidence(case: Path, record: object) -> bool:
    if not isinstance(record, dict):
        return False
    relative, declared = record.get("path"), record.get("sha256")
    if not isinstance(declared, str) or len(declared) != 64:
        return False
    try:
        return digest(case_file(case, relative)) == declared.lower()
    except (OSError, ValueError):
        return False


def read_manifest(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    if not isinstance(manifest, dict):
        raise ValueError("manifest root must be an object")
    return manifest


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def safe_name(text: str) -> str:
    import re
    import unicodedata
    if not isinstance(text, str):
        return ""
    return re.sub(r"[^\w-]+", "-", unicodedata.normalize("NFC", text).lower()).strip("-_ ")[:64]
