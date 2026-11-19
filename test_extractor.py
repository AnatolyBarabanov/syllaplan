# test_extractor.py -- local dev harness, do not commit.
import json
from pathlib import Path
import interfaces

HERE = Path(__file__).parent
SYLLABI = HERE / "syllabi"
KEY = json.loads((HERE / "answer_key_extra.json").read_text(encoding="utf-8"))

FILES = {
    "CMPSC446": "CMPSC446_DataMining_Alex.txt",
    "CMPSC412": "CMPSC412_DataStructuresLab_Ergi.txt",
    "CMPSC413": "CMPSC413_AlgorithmsLab_Ergi.txt",
    # "CMPSC457": "CMPSC457_ComputerGraphics_Ergi.doc",  # .doc -- skip until text
}

expected = {c["id"]: c for c in KEY["courses"]}

for cid, fname in FILES.items():
    path = SYLLABI / fname
    if not path.exists():
        print(f"[skip] {fname} not found")
        continue
    got = interfaces.extract_syllabus(fname, path.read_bytes())
    want = expected[cid]
    print(f"\n=== {cid} ===")
    if got is None:
        print("  extractor returned None"); continue
    for key in ("code", "title", "instructor", "section", "course_type"):
        ok = got.get(key) == want.get(key)
        print(f"  {key:14s} {'OK' if ok else 'DIFF'}  got={got.get(key)!r}  want={want.get(key)!r}")
    print(f"  meetings       got={len(got.get('meetings', []))}  want={len(want.get('meetings', []))}")
    print(f"  grading        got={len(got.get('grading', []))}  want={len(want.get('grading', []))}")
    print(f"  schedule       got={len(got.get('schedule', []))}  want={len(want.get('schedule', []))}")
    print(f"  events         got={len(got.get('events', []))}  want={len(want.get('events', []))}")
