"""Write one instruction file per helper run from prompts.md."""
import re
import sys
from pathlib import Path

base = Path(sys.argv[1])
text = Path(__file__).with_name("prompts.md").read_text()
quoted = lambda body: "\n".join(line[2:] for line in body.splitlines() if line.startswith(">"))
parts = {m[1].strip(): quoted(m[2]) for m in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.S | re.M)}
(base / "prompts").mkdir(exist_ok=True)
for method in ("toc", "agent", "whole", "score", "judge"):
    for doc in ("NCT05035082", "NCT04973696"):
        for run in range(1, 6):
            name = f"{method}_{doc}_{run}"
            body = parts["Shared part"] + "\n\nYour method:\n" + parts[method]
            if method == "score":                        # its own output format
                body = body.replace("Write only this JSON to OUT: {\"purpose\": [numbers], \"procedures\": [...], \"alternatives\": [...], \"risks\": [...]}", "Write only JSON to OUT.")
            for old, new in (("CANDIDATES", str(base / "candidates" / f"{name}.txt")), ("OUT", str(base / "out" / f"{name}.json")), ("RUN", name)):
                body = re.sub(rf"\b{old}\b", new, body)
            body = re.sub(r"\bD\b", str(base / doc), body)
            (base / "prompts" / f"{name}.txt").write_text(body + "\n")
