from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE_TYPES = {".json", ".pbip", ".pbir", ".pbism", ".tmdl"}

def validate(root):
    failures = []
    count = 0
    for path in sorted(root.rglob("*")):
        if any(part in {".git", ".venv", ".pbi", "__pycache__", ".pytest_cache"} for part in path.relative_to(root).parts):
            continue
        if not path.is_file() or (path.suffix.lower() not in SOURCE_TYPES and path.name != ".platform"):
            continue
        count += 1
        try:
            text = path.read_bytes().decode("utf-8")
            if text.startswith("\ufeff") or "\x00" in text:
                raise ValueError("BOM or NUL detected, expected UTF-8 without BOM")
            if path.suffix.lower() != ".tmdl":
                json.loads(text)
        except ValueError as error:
            failures.append(f"{path.relative_to(root)} - {error}")
    if failures or not count:
        sys.exit("\n".join(failures) or "No Power BI source files found")
    print(f"Validated {count} UTF-8 files and JSON syntax")

if __name__ == "__main__":
    validate(ROOT)
