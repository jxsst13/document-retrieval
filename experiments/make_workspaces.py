"""One folder per document for the helpers: the passages and nothing else (no labels, no plans)."""
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from docretrieval.passages import passages  # noqa: E402
from docretrieval.tools import toc  # noqa: E402

for doc_id in ("NCT05035082", "NCT04973696"):
    folder = Path(sys.argv[1], doc_id)
    folder.mkdir(parents=True, exist_ok=True)
    ps = [asdict(p) for p in passages(json.loads((ROOT / "data" / f"{doc_id}.json").read_text()))]
    (folder / "passages.json").write_text(json.dumps(ps, ensure_ascii=False))
    (folder / "toc.txt").write_text(toc(ps))
    texts = [f"[{p['id']}] {' > '.join(p['path'])}\n{p['text']}\n" for p in ps]
    parts, size = [[]], 0
    for t in texts:                                      # files small enough to be read in one go
        if size + len(t) > 45_000:
            parts.append([])
            size = 0
        parts[-1].append(t)
        size += len(t)
    for n, part in enumerate(parts, 1):
        (folder / f"document_{n}.txt").write_text("\n".join(part))
