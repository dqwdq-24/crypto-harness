#!/usr/bin/env python3
"""Fill SHA-256 fields for declared source, formal, and log artifacts."""

import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def safe_path(root, rel):
    candidate = Path(rel)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("artifact path escapes case root: " + str(rel))
    target = (root / candidate).resolve()
    target.relative_to(root.resolve())
    if not target.is_file():
        raise FileNotFoundError(target)
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    args = parser.parse_args()
    manifest = Path(args.manifest).resolve()
    root = manifest.parent
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if data.get("schema_version") != 3:
        raise SystemExit("schema_version 3 is required")
    for document in data.get("source_documents", []):
        document["sha256"] = digest(safe_path(root, document["path"]))
    for item in data.get("obligations", []):
        run = item.get("run")
        if not isinstance(run, dict):
            continue
        run["input_sha256"] = {rel: digest(safe_path(root, rel)) for rel in item.get("formal_files", [])}
        run["log_sha256"] = {rel: digest(safe_path(root, rel)) for rel in item.get("logs", [])}
    manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(str(manifest))


if __name__ == "__main__":
    main()
