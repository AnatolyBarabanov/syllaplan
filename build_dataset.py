"""Turn seed_labels.txt (bracket notation) into labeled_announcements.jsonl.

Run once to (re)create the dataset:  python build_dataset.py
After that, the app's "Label data" page appends new labeled sentences to the JSONL.
"""
import json
from pathlib import Path

from tagging import from_brackets

BASE = Path(__file__).parent


def main() -> None:
    rows = []
    for line in (BASE / "seed_labels.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        group, marked = line.split("\t", 1)
        text, tokens, tags = from_brackets(marked)
        rows.append({"id": f"{group}#{sum(r['group'] == group for r in rows) + 1}", "group": group,
                     "text": text, "tokens": tokens, "tags": tags, "labeled_by": "seed (verify)"})
    with open(BASE / "labeled_announcements.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tags = [t for r in rows for t in r["tags"]]
    print(f"{len(rows)} sentences, {len(tags)} words, {len({r['group'] for r in rows})} sources")
    print({t: tags.count(t) for t in ["COURSE", "TYPE", "DATE", "TIME", "TOPIC", "O"]})


if __name__ == "__main__":
    main()
