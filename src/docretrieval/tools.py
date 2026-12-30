"""Search and read tools for an agent, with hard limits so that no loop can run forever.

    python -m docretrieval.tools WORKSPACE RUN toc
    python -m docretrieval.tools WORKSPACE RUN search "nausea"
    python -m docretrieval.tools WORKSPACE RUN read 12 13 14

WORKSPACE holds passages.json. Every call is logged under WORKSPACE/runs/RUN.jsonl; repeated calls and calls
past a limit are refused.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

MAX_CALLS = 40
MAX_READ_CHARS = 120_000
MAX_HITS = 25


def toc(passages):
    """Headings in order, each with the numbers of its own passages; parents without text are shown too."""
    lines, last = [], ()
    for p in passages:
        path = tuple(p["path"])
        if path != last or not lines:
            same = 0
            while same < min(len(path), len(last)) and path[same] == last[same]:
                same += 1
            for depth in range(min(same, len(path) - 1), len(path)):
                lines.append([depth, path[depth], p["page"], None, None])
            lines[-1][3] = p["id"]
            last = path
        lines[-1][4] = p["id"]
    return "\n".join(f"{'  ' * d}{t} (page {page})" + (f" [passages {a}-{b}]" if a is not None else "") for d, t, page, a, b in lines)


def search(passages, query):
    words = [w for w in re.split(r"\s*\|\s*", query.strip()) if w]
    pattern = re.compile("|".join(re.escape(w) for w in words), re.I)
    out = []
    for p in passages:
        m = pattern.search(p["text"])
        if m:
            start = max(0, m.start() - 80)
            out.append(f"[{p['id']}] {p['path'][-1][:60]}: ...{p['text'][start:m.end() + 120]}...".replace("\n", " "))
    more = f"\n({len(out) - MAX_HITS} more hits; use a narrower term)" if len(out) > MAX_HITS else ""
    return ("\n".join(out[:MAX_HITS]) or "no hits") + more


def main(workspace, run, command, *args):
    passages = json.loads(Path(workspace, "passages.json").read_text())
    log = Path(workspace, "runs", f"{run}.jsonl")
    log.parent.mkdir(exist_ok=True)
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    call = {"command": command, "args": list(args)}
    if len(calls) >= MAX_CALLS:
        return "LIMIT: no calls left. Answer with what you have."
    if any(c["command"] == command and c["args"] == call["args"] for c in calls):
        return "REPEATED: you already made this call."
    if command == "toc":
        result = toc(passages)
    elif command == "search":
        result = search(passages, args[0])
    elif command == "read":
        used = sum(c.get("chars", 0) for c in calls)
        seen = {i for c in calls for i in c.get("ids", [])}
        ids = [int(a) for a in args if int(a) not in seen and 0 <= int(a) < len(passages)]
        result = "\n\n".join(f"[{i}] {' > '.join(passages[i]['path'])}\n{passages[i]['text']}" for i in ids) or "nothing new to read"
        if used + len(result) > MAX_READ_CHARS:
            return "LIMIT: reading budget is used up. Answer with what you have."
        call |= {"chars": len(result), "ids": ids}
    else:
        return "commands: toc, search, read"
    with log.open("a") as file:
        file.write(json.dumps(call) + "\n")
    return result


if __name__ == "__main__":
    print(main(*sys.argv[1:]))
