#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import zipfile
from collections import Counter
from pathlib import Path

LANG_EXT = {
    ".c": "C", ".h": "C/C++ header", ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
    ".rs": "Rust", ".py": "Python", ".sage": "SageMath", ".java": "Java", ".go": "Go",
    ".s": "Assembly", ".S": "Assembly", ".asm": "Assembly", ".v": "Rocq/Coq or Verilog",
    ".ec": "EasyCrypt", ".pv": "ProVerif", ".spthy": "Tamarin", ".thy": "Isabelle"
}
DOC_EXT = {".pdf", ".md", ".txt", ".rst", ".doc", ".docx"}
BUILD_NAMES = {"Makefile", "makefile", "CMakeLists.txt", "meson.build", "Cargo.toml", "build.gradle", "pom.xml"}

def sha256_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def classify(names):
    ext_counts = Counter()
    lang_counts = Counter()
    docs, kats, tests, builds, params, security = [], [], [], [], [], []
    implementations = set()
    for name in names:
        p = Path(name)
        ext = p.suffix
        if ext:
            ext_counts[ext.lower()] += 1
        if ext in LANG_EXT:
            lang_counts[LANG_EXT[ext]] += 1
        low = name.lower()
        base = p.name
        if ext.lower() in DOC_EXT or base.lower().startswith("readme"):
            docs.append(name)
        if "kat" in low or "test_vector" in low or "test-vector" in low:
            kats.append(name)
        if any(tok in low for tok in ["/test/", "/tests/", "test_", "_test."]):
            tests.append(name)
        if base in BUILD_NAMES:
            builds.append(name)
        if base.lower() in {"params.h", "params.c", "parameters.h", "parameters.c"} or "parameter" in low:
            params.append(name)
        if any(tok in low for tok in ["security", "proof", "specification", "specifications", "paper"]):
            security.append(name)
        parts = p.parts
        for i, part in enumerate(parts):
            pl = part.lower()
            if "implementation" in pl and i + 1 < len(parts):
                implementations.add("/".join(parts[:i+2]))
                break
    return {
        "extensions": dict(ext_counts.most_common()),
        "languages": dict(lang_counts.most_common()),
        "documents": docs[:200],
        "kat_or_vectors": kats[:200],
        "tests": tests[:200],
        "build_files": builds[:200],
        "parameter_files": params[:200],
        "security_relevant_documents": security[:200],
        "implementation_roots": sorted(implementations)[:100]
    }

def inventory_zip(path: Path):
    with zipfile.ZipFile(path) as zf:
        infos = [x for x in zf.infolist() if not x.is_dir()]
        names = [x.filename for x in infos]
        return {
            "source_type": "zip",
            "source_path": str(path.resolve()),
            "sha256": sha256_file(path),
            "file_count": len(infos),
            "uncompressed_bytes": sum(x.file_size for x in infos),
            **classify(names),
            "sample_files": names[:300]
        }

def tree_hash(path: Path, files):
    h = hashlib.sha256()
    for f in files:
        rel = f.relative_to(path).as_posix()
        h.update(rel.encode() + b"\0")
        h.update(bytes.fromhex(sha256_file(f)))
    return h.hexdigest()

def inventory_dir(path: Path):
    files = sorted(p for p in path.rglob("*") if p.is_file())
    names = [p.relative_to(path).as_posix() for p in files]
    return {
        "source_type": "directory",
        "source_path": str(path.resolve()),
        "sha256": tree_hash(path, files),
        "file_count": len(files),
        "uncompressed_bytes": sum(p.stat().st_size for p in files),
        **classify(names),
        "sample_files": names[:300]
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--output")
    args = ap.parse_args()
    path = Path(args.source).expanduser().resolve()
    if not path.exists():
        raise SystemExit(f"source not found: {path}")
    if path.is_file() and zipfile.is_zipfile(path):
        data = inventory_zip(path)
    elif path.is_dir():
        data = inventory_dir(path)
    elif path.is_file():
        data = {
            "source_type": "file", "source_path": str(path), "sha256": sha256_file(path),
            "file_count": 1, "uncompressed_bytes": path.stat().st_size, **classify([path.name]), "sample_files": [path.name]
        }
    else:
        raise SystemExit("unsupported source type")
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text, end="")

if __name__ == "__main__":
    main()
