"""Check current user-guide links; historical readouts refer to their original workspace."""

from pathlib import Path
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
errors = []
documents = list(ROOT.glob("*.md")) + [
    p for p in (ROOT / "docs").rglob("*.md") if "readouts" not in p.parts
]
for document in documents:
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", document.read_text()):
        target = target.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if not (document.parent / unquote(target)).exists():
            errors.append(f"{document.relative_to(ROOT)} -> {target}")
if errors:
    raise SystemExit("Broken current-document links:\n" + "\n".join(errors))
print(f"Checked links in {len(documents)} current documents")
