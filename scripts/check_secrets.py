#!/usr/bin/env python3
"""
Secrets scanner: fails if any API key pattern leaks into the source tree
or the submission ZIP. Run in CI and before packaging:

    python scripts/check_secrets.py

Exit code 1 on any leak.
"""
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

KEY_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),          # Google API key
    re.compile(r"sk-[0-9A-Za-z]{20,}"),              # OpenAI-style
    re.compile(r"ghp_[0-9A-Za-z]{20,}"),             # GitHub PAT
    re.compile(r"AKIA[0-9A-Z]{16}"),                 # AWS access key
]

SKIP_DIRS = {".git", "output", "__pycache__", ".venv", "venv", "node_modules"}
SKIP_FILES = {".env"}  # .env itself is allowed on disk, never in the ZIP


def scan_text(text: str, source: str) -> list:
    hits = []
    for pat in KEY_PATTERNS:
        for m in pat.finditer(text):
            hits.append(f"{source}: pattern {pat.pattern[:20]}... near: {m.group(0)[:12]}...")
    return hits


def scan_tree() -> list:
    hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name in SKIP_FILES:
            continue
        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".zip", ".pyc", ".xlsx"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        hits.extend(scan_text(text, str(path.relative_to(ROOT))))
    return hits


def scan_zip() -> list:
    hits = []
    for z in ROOT.glob("output/*.zip"):
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                if name.endswith((".py", ".md", ".json", ".txt", ".yml", ".yaml",
                                  ".example", ".gitignore", ".sh", "Makefile")):
                    text = zf.read(name).decode("utf-8", errors="ignore")
                    hits.extend(scan_text(text, f"{z.name}:{name}"))
    return hits


def main() -> int:
    hits = scan_tree() + scan_zip()
    if hits:
        print("SECRETS SCAN FAILED:")
        for h in hits:
            print(f"  - {h}")
        return 1
    print("Secrets scan: PASS — no API key patterns in source tree or ZIP.")
    return 0


if __name__ == "__main__":
    sys.exit(main())