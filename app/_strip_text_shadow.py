import re
from pathlib import Path

ROOT = Path(__file__).parent / "styles"
# text-shadow:... ends at ; or just before }
PAT = re.compile(r"text-shadow\s*:[^;{}]+(?=;|\})", re.I)

n_files = n_hits = 0
for path in sorted(ROOT.rglob("*.html")):
    text = path.read_text(encoding="utf-8")
    new, count = PAT.subn("", text)
    if not count:
        continue
    new = re.sub(r";{2,}", ";", new)
    new = re.sub(r";\s*}", "}", new)
    new = re.sub(r"{\s*;", "{", new)
    path.write_text(new, encoding="utf-8")
    n_files += 1
    n_hits += count
    print(f"{count:2d}  {path.parent.name}")

remain = [
    p.parent.name
    for p in ROOT.rglob("*.html")
    if re.search(r"text-shadow", p.read_text(encoding="utf-8"), re.I)
]
print(f"done files={n_files} removals={n_hits}")
print("remaining:", remain)
