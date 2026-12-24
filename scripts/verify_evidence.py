"""Check every quote and link in data/evidence.csv against the fetched snapshots, and
every claim of absence in data/absences.csv (words that must NOT be on a page).

Local-only (needs evidence/snapshots from scripts/fetch_sources.py). Writes
evidence/verification.txt, which is committed as the record of the check.
'data' rows are checked in CI by tests/evidence.test.mjs instead.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "evidence" / "snapshots"


def norm(s: str) -> str:
    return " ".join(s.replace("​", "").replace("\xa0", " ").split())


def absence_rows() -> list[dict]:
    rows = list(csv.DictReader(open(ROOT / "data" / "absences.csv", encoding="utf-8")))
    for line, r in enumerate(rows, start=2):
        r["line"] = line
    return rows


def words_found(text: str, not_present: str) -> list[str]:
    """The words of a data/absences.csv row that are on the page after all (case ignored)."""
    text = norm(text).lower()
    return [w for w in not_present.split(";") if norm(w).lower() in text]


def main() -> int:
    sources = {r["id"]: r for r in csv.DictReader(open(ROOT / "evidence" / "sources.csv", encoding="utf-8"))}
    links = list(csv.DictReader(open(ROOT / "evidence" / "link-audit.csv", encoding="utf-8")))
    rows = list(csv.DictReader(open(ROOT / "data" / "evidence.csv", encoding="utf-8")))
    out, bad = [], 0
    for i, r in enumerate(rows, start=2):
        sid, kind, ev, target = r["source_id"], r["type"], norm(r["evidence"]), r["target"]
        ok, detail = True, ""
        if kind == "quote":
            text = norm((SNAP / f"{sid}.txt").read_text(encoding="utf-8"))
            ok = ev in text
        elif kind == "html":
            soup = BeautifulSoup((SNAP / f"{sid}.html").read_text(encoding="utf-8"), "html.parser")
            ok = ev in norm(soup.get_text(" "))
        elif kind == "link":
            # The link audit drops #fragments (a hash-bang route keeps only the host part).
            hits = [l for l in links if l["source_id"] == sid and ev in norm(l["link_text"]) and (not target or l["href"].rstrip("/") == target.split("#")[0].rstrip("/"))]
            ok = bool(hits)
            detail = f" -> HTTP {hits[0]['status']} {hits[0]['final_url']}" if hits else ""
        elif kind == "data":
            detail = " (checked in CI by tests/evidence.test.mjs)"
        else:
            ok, detail = False, " unknown type"
        when = sources[sid]["fetched_utc"] if sid in sources else ""
        out.append(f"{'PASS' if ok else 'FAIL'} line {i} {r['issue_id']} {sid or '-'} {kind}{detail} [{when}] {ev[:90]}")
        bad += 0 if ok else 1
    summary = f"{len(rows) - bad}/{len(rows)} evidence rows verified against snapshots fetched {min(s['fetched_utc'] for s in sources.values())} to {max(s['fetched_utc'] for s in sources.values())}."
    absences, broken = absence_rows(), 0
    for r in absences:
        sid = r["source_id"]
        page = SNAP / f"{sid}.txt" if r["look_in"] == "text" else next(p for p in SNAP.glob(f"{sid}.*") if p.suffix != ".txt")
        text = page.read_text(encoding="utf-8")
        found = words_found(text, r["not_present"])
        ok = bool(text.strip()) and not found
        detail = "" if ok else f" FOUND: {', '.join(found) or 'empty page copy'}"
        out.append(f"{'PASS' if ok else 'FAIL'} absence line {r['line']} {r['claim_in']} {sid} {r['look_in']} [{sources[sid]['fetched_utc']}] {r['not_present']}{detail}")
        broken += 0 if ok else 1
    summary += f"\n{len(absences) - broken}/{len(absences)} absence rows verified: none of the listed words is in the page copy."
    bad += broken
    (ROOT / "evidence" / "verification.txt").write_text(summary + "\n" + "\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(summary)
    for line in out:
        if line.startswith("FAIL"):
            print(line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
