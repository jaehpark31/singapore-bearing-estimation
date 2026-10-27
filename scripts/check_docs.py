"""Check local links in the repository documentation."""

from pathlib import Path
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
errors = []
documents = (
    list(ROOT.glob("*.md"))
    + list((ROOT / "docs").rglob("*.md"))
    + list((ROOT / "reference_results").rglob("*.md"))
    + list((ROOT / "data" / "recorded").glob("README.md"))
    + list((ROOT / "data" / "recorded").glob("*/v*/README.md"))
    + list((ROOT / "data" / "recorded").glob("*/*/v*/README.md"))
)
for document in documents:
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", document.read_text()):
        target = target.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if not (document.parent / unquote(target)).exists():
            errors.append(f"{document.relative_to(ROOT)} -> {target}")
if errors:
    raise SystemExit("Broken document links:\n" + "\n".join(errors))
print(f"Checked links in {len(documents)} documents")
