"""Evidence gate shared by every skill in signal-to-pipeline.

The model proposes facts; this module decides which of them are allowed to count.
It never edits a fact. It only accepts it, or says why it didn't.

Usage as a script:
    python evidence_gate.py candidates.json [--fetch]

Exit code 0 when every candidate passes, 1 when any candidate needs verification.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.request
from typing import Any

SOURCE_TYPES = {
    "press_release", "news", "grant_database", "job_posting",
    "company_site", "regulatory", "registry",
}
BLOCKED_HOSTS = ("linkedin.com/in/",)  # personal profiles are never a source
FACT_KEYS = ("hq_country", "segment", "employee_band", "ai_in_core_product", "parent_company")
MIN_EXCERPT_WORDS, MAX_EXCERPT_WORDS = 3, 25


def parse_date(value: str) -> tuple[dt.date, str]:
    """Return (date, precision). Month-only dates map to the 1st, the older end."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        return dt.date.fromisoformat(value), "day"
    if re.fullmatch(r"\d{4}-\d{2}", value or ""):
        y, m = value.split("-")
        return dt.date(int(y), int(m), 1), "month"
    raise ValueError(f"bad date '{value}' (want YYYY-MM-DD or YYYY-MM)")


def check_evidence(ev: dict[str, Any], run_date: dt.date) -> list[str]:
    problems = []
    eid = ev.get("id", "?")
    url = ev.get("url", "")
    if not url.startswith("https://"):
        problems.append(f"{eid}: url must be https")
    if any(b in url for b in BLOCKED_HOSTS):
        problems.append(f"{eid}: personal profiles are not allowed as sources")
    for key in ("claim", "publisher", "excerpt", "retrieved_date", "published_date"):
        if not ev.get(key):
            problems.append(f"{eid}: missing {key}")
    if ev.get("source_type") not in SOURCE_TYPES:
        problems.append(f"{eid}: source_type must be one of {sorted(SOURCE_TYPES)}")
    if ev.get("published_date"):
        try:
            d, _ = parse_date(ev["published_date"])
            if d > run_date:
                problems.append(f"{eid}: published_date is after the run date")
        except ValueError as e:
            problems.append(f"{eid}: {e}")
    words = len((ev.get("excerpt") or "").split())
    if ev.get("excerpt") and not MIN_EXCERPT_WORDS <= words <= MAX_EXCERPT_WORDS:
        problems.append(f"{eid}: excerpt is {words} words (allowed {MIN_EXCERPT_WORDS}-{MAX_EXCERPT_WORDS})")
    return problems


def gate_candidate(cand: dict[str, Any], run_date: dt.date) -> list[str]:
    """Return a list of problems. Empty list means the candidate passes."""
    problems: list[str] = []
    evidence = {e.get("id"): e for e in cand.get("evidence", [])}
    for ev in evidence.values():
        problems += check_evidence(ev, run_date)

    for key, fact in (cand.get("facts") or {}).items():
        if not isinstance(fact, dict) or fact.get("value") in (None, ""):
            continue
        ids = fact.get("evidence") or []
        if not ids:
            problems.append(f"fact {key}: value given without evidence")
        for i in ids:
            if i not in evidence:
                problems.append(f"fact {key}: evidence id {i} not found")

    for n, sig in enumerate(cand.get("signals", []), 1):
        label = f"signal {n} ({sig.get('type', '?')})"
        if not sig.get("date"):
            problems.append(f"{label}: no date, so freshness can't be checked")
        else:
            try:
                d, _ = parse_date(sig["date"])
                if d > run_date:
                    problems.append(f"{label}: date is after the run date")
            except ValueError as e:
                problems.append(f"{label}: {e}")
        ids = sig.get("evidence") or []
        if not ids:
            problems.append(f"{label}: no evidence")
        for i in ids:
            if i not in evidence:
                problems.append(f"{label}: evidence id {i} not found")
    return problems


def _normalise(text: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = text.translate(str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " "}))
    return re.sub(r"\s+", " ", text).strip().lower()


def excerpt_on_page(ev: dict[str, Any], timeout: int = 20) -> tuple[bool, str]:
    """Fetch the page and look for the excerpt. Network access needed."""
    req = urllib.request.Request(ev["url"], headers={"User-Agent": "signal-to-pipeline/0.1 (evidence check)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = resp.headers.get("Content-Type", "")
            body = resp.read()
    except Exception as e:  # noqa: BLE001 - report any fetch failure as-is
        return False, f"could not fetch ({e.__class__.__name__})"
    if "pdf" in ctype.lower() or body[:5] == b"%PDF-":
        return False, "PDF source: check the excerpt by hand"
    page = body.decode("utf-8", errors="replace")
    found = _normalise(ev["excerpt"]) in _normalise(page)
    return found, "found" if found else "excerpt not on page"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("candidates")
    ap.add_argument("--fetch", action="store_true", help="also fetch each URL and look for the excerpt")
    args = ap.parse_args()

    data = json.load(open(args.candidates, encoding="utf-8"))
    run_date = dt.date.fromisoformat(data["run"]["run_date"])
    failed = 0
    for cand in data["candidates"]:
        problems = gate_candidate(cand, run_date)
        if args.fetch:
            for ev in cand.get("evidence", []):
                ok, note = excerpt_on_page(ev)
                if not ok:
                    problems.append(f"{ev['id']}: {note} ({ev['url']})")
        status = "PASS" if not problems else "NEEDS VERIFICATION"
        failed += bool(problems)
        print(f"{status:<19} {cand['name']}")
        for p in problems:
            print(f"    - {p}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
