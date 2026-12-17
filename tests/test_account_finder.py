"""Tests for the account finder's deterministic parts. Run: python -m pytest -q"""
import copy
import datetime as dt
import filecmp
import json
import pathlib
import subprocess
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "account-finder" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evidence_gate import gate_candidate, parse_date  # noqa: E402
from score_accounts import gate_routing, score_signals  # noqa: E402

CFG = yaml.safe_load(open(ROOT / "config" / "icp.emea-life-sciences.yaml"))
RUN = dt.date(2026, 12, 17)


def ev(i="e1", **kw):
    base = {"id": i, "claim": "c", "url": "https://example.org/a", "publisher": "p",
            "published_date": "2026-12-01", "retrieved_date": "2026-12-17",
            "excerpt": "three word excerpt here", "source_type": "news"}
    return {**base, **kw}


def cand(**kw):
    base = {"name": "Acme Bio", "facts": {"hq_country": {"value": "DE", "evidence": ["e1"]}},
            "signals": [{"type": "funding_round", "date": "2026-12-01", "summary": "s",
                         "attributes": {"amount": 100_000_000, "currency": "EUR"}, "evidence": ["e1"]}],
            "evidence": [ev()]}
    return {**base, **kw}


def test_shared_gate_matches_skill_copy():
    assert filecmp.cmp(ROOT / "shared" / "evidence_gate.py", SCRIPTS / "evidence_gate.py", shallow=False)


def test_month_dates_age_from_first_of_month():
    assert parse_date("2026-11") == (dt.date(2026, 11, 1), "month")


def test_fact_without_evidence_fails():
    c = cand(facts={"hq_country": {"value": "DE"}})
    assert any("without evidence" in p for p in gate_candidate(c, RUN))


def test_personal_profiles_rejected():
    c = cand(evidence=[ev(url="https://www.linkedin.com/in/someone")])
    assert any("personal profiles" in p for p in gate_candidate(c, RUN))


def test_undated_signal_fails():
    c = cand()
    c["signals"][0]["date"] = None
    assert any("no date" in p for p in gate_candidate(c, RUN))


def test_future_date_fails():
    c = cand(evidence=[ev(published_date="2027-01-05")])
    assert any("after the run date" in p for p in gate_candidate(c, RUN))


def test_excluded_parent_wins_over_missing_country():
    c = cand(facts={"hq_country": {"value": None}, "parent_company": {"value": "Alphabet", "evidence": ["e1"]}})
    bucket, _ = gate_routing(c, CFG, None)
    assert bucket == "excluded"


def test_territory_filter():
    bucket, _ = gate_routing(cand(), CFG, CFG["geography"]["territories"]["uki"])
    assert bucket == "out_of_territory"


def test_known_customer_routes_to_expansion():
    _, motion = gate_routing(cand(name="Novo Nordisk"), CFG, None)
    assert motion == "expansion"


def test_stale_signal_dropped():
    c = cand()
    c["signals"][0]["date"] = "2026-06-01"
    pts, kept, stale = score_signals(c, CFG, RUN, set())
    assert pts == 0 and not kept and "window is 75" in stale[0]["dropped"]


def test_second_signal_of_same_type_counts_half():
    c = cand()
    c["signals"].append(copy.deepcopy(c["signals"][0]))
    _, kept, _ = score_signals(c, CFG, RUN, set())
    assert kept[1]["points"] == round(kept[0]["raw_points"] * 0.5, 1)


def test_sample_run_is_deterministic(tmp_path):
    sample = ROOT / "samples" / "emea-life-sciences" / "2026-12-17"
    cmd = [sys.executable, str(SCRIPTS / "score_accounts.py"), str(sample / "candidates.json"),
           "--config", str(ROOT / "config" / "icp.emea-life-sciences.yaml"), "--out-dir", str(tmp_path)]
    subprocess.run(cmd, check=True, capture_output=True)
    fresh = json.load(open(tmp_path / "scored.json"))
    committed = json.load(open(sample / "scored.json"))
    assert [(a["name"], a["score"]) for a in fresh["ranked"]] == [(a["name"], a["score"]) for a in committed["ranked"]]
