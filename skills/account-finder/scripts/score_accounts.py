"""Score researched candidates against an ICP config. Deterministic: same input, same ranking.

    python score_accounts.py candidates.json --config icp.yaml --out-dir runs/2026-12-17 \
        [--territory dach] [--history runs/]

Writes scored.json (machine-readable, read by the research-brief skill) and digest.md (for a human).
The model never assigns a score. It only supplies sourced facts and signals; this script does the rest.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from evidence_gate import gate_candidate, parse_date  # noqa: E402

COUNTRY_NAMES = {
    "GB": "UK", "IE": "Ireland", "DE": "Germany", "CH": "Switzerland", "NL": "Netherlands",
    "BE": "Belgium", "DK": "Denmark", "SE": "Sweden", "FR": "France", "AT": "Austria",
    "NO": "Norway", "FI": "Finland", "ES": "Spain", "IT": "Italy", "IL": "Israel",
    "PL": "Poland", "PT": "Portugal", "CZ": "Czechia", "AE": "UAE", "SA": "Saudi Arabia",
    "LV": "Latvia", "EE": "Estonia", "LT": "Lithuania", "HU": "Hungary", "GR": "Greece",
    "US": "US",
}
GENERIC_FIT_KEYS = {"segment_points", "employee_band_points", "ai_in_core_product_points"}
FIT_CAP = 40


def fact(cand: dict, key: str):
    f = (cand.get("facts") or {}).get(key) or {}
    return f.get("value")


def band_value(bands: list, value: float) -> float:
    chosen = None
    for threshold, mult in bands:
        if value >= threshold:
            chosen = mult
    return chosen if chosen is not None else bands[0][1]


def signal_strength(sig: dict, scfg: dict, fx: dict) -> tuple[float, str | None]:
    rule = scfg.get("strength") or {"by": "none"}
    by = rule.get("by", "none")
    attrs = sig.get("attributes") or {}
    if by == "none":
        return 1.0, None
    if by == "amount_eur":
        amount, cur = attrs.get("amount"), attrs.get("currency")
        if amount is None or cur not in fx:
            return 0.5, "amount or currency missing, counted at 0.5"
        return band_value(rule["bands"], amount * fx[cur]), None
    if "bands" in rule:
        v = attrs.get(by)
        return (band_value(rule["bands"], v), None) if v is not None else (0.5, f"{by} missing, counted at 0.5")
    v = attrs.get(by)
    if v in rule.get("values", {}):
        return rule["values"][v], None
    return 0.5, f"{by} '{v}' not in config, counted at 0.5"


def score_fit(cand: dict, cfg: dict) -> tuple[float, list[str]]:
    fit_cfg, notes, pts = cfg["fit"], [], 0.0
    geo = cfg["geography"]
    if not geo.get("any"):
        country = fact(cand, "hq_country")
        for tier, countries in geo["tiers"].items():
            if country in countries:
                pts += geo["points_by_tier"][tier]
                notes.append(f"tier {tier} country +{geo['points_by_tier'][tier]}")
    seg = fact(cand, "segment")
    if seg is not None:
        p = fit_cfg.get("segment_points", {}).get(seg)
        if p is None:
            notes.append(f"segment '{seg}' not in config +0")
        else:
            pts += p
            notes.append(f"segment +{p}")
    else:
        notes.append("segment unknown +0")
    band = fact(cand, "employee_band")
    if band is not None and band in fit_cfg.get("employee_band_points", {}):
        pts += fit_cfg["employee_band_points"][band]
        notes.append(f"size {band} +{fit_cfg['employee_band_points'][band]}")
    elif fit_cfg.get("employee_band_points"):
        notes.append("size unknown +0")
    if fact(cand, "ai_in_core_product") is True and fit_cfg.get("ai_in_core_product_points"):
        pts += fit_cfg["ai_in_core_product_points"]
        notes.append(f"AI in core product +{fit_cfg['ai_in_core_product_points']}")
    for key, p in fit_cfg.items():
        if key.endswith("_points") and key not in GENERIC_FIT_KEYS and isinstance(p, (int, float)):
            if fact(cand, key[: -len("_points")]) is True:
                pts += p
                notes.append(f"{key[: -len('_points')]} +{p}")
    return min(pts, FIT_CAP), notes


def gate_routing(cand: dict, cfg: dict, territory: list[str] | None) -> tuple[str | None, str]:
    """Return (bucket, reason) for candidates that should not be ranked, else (None, motion)."""
    parent = fact(cand, "parent_company")
    excl = cfg.get("exclusions") or {}
    if parent and any(p.lower() in str(parent).lower() for p in excl.get("parent_in", [])):
        return "excluded", f"{excl.get('reason', 'excluded parent')} (parent: {parent})"
    geo = cfg["geography"]
    if not geo.get("any"):
        country = fact(cand, "hq_country")
        if country is None:
            return "needs_verification", "HQ country not sourced, so territory can't be checked"
        if country in geo.get("excluded_countries", []):
            return "excluded", f"{country} is an excluded country"
        all_tiers = {c for cs in geo["tiers"].values() for c in cs}
        if country not in all_tiers:
            return "out_of_territory", f"HQ {country} is outside EMEA tiers"
        if territory and country not in territory:
            return "out_of_territory", f"HQ {country} is outside the selected territory"
    for req, want in (cfg["fit"].get("required") or {}).items():
        if fact(cand, req) != want:
            return "needs_verification", f"required fact '{req}' not sourced as {want}"
    for rel in cfg.get("known_relationships") or []:
        if rel["name"].lower() == cand["name"].lower():
            return None, rel.get("motion", "expansion")
    return None, "new_logo"


def score_signals(cand, cfg, run_date, seen: set) -> tuple[float, list[dict], list[dict]]:
    fx = cfg.get("fx_to_eur", {})
    kept, stale = [], []
    for sig in cand.get("signals", []):
        scfg = cfg["signals"].get(sig["type"])
        if scfg is None:
            stale.append({**sig, "dropped": f"signal type '{sig['type']}' not in this config"})
            continue
        d, precision = parse_date(sig["date"])
        age = (run_date - d).days
        if age > scfg["freshness_days"]:
            stale.append({**sig, "dropped": f"{age} days old, window is {scfg['freshness_days']}"})
            continue
        strength, note = signal_strength(sig, scfg, fx)
        decay = 0.5 ** (age / scfg["half_life_days"])
        first_url = next((e["url"] for e in cand["evidence"] if e["id"] in sig["evidence"]), "")
        kept.append({
            **sig, "label": scfg.get("label", sig["type"]), "age_days": age, "date_precision": precision,
            "strength": strength, "decay": round(decay, 3), "strength_note": note,
            "raw_points": scfg["weight"] * strength * decay, "source_url": first_url,
            "new": (cand["name"].lower(), first_url) not in seen,
        })
    kept.sort(key=lambda s: s["raw_points"], reverse=True)
    counts: dict[str, int] = {}
    for s in kept:
        counts[s["type"]] = counts.get(s["type"], 0) + 1
        s["points"] = round(s["raw_points"] * (1.0 if counts[s["type"]] == 1 else 0.5), 1)
    total = min(sum(s["points"] for s in kept), cfg.get("signal_cap", 60))
    return total, kept, stale


def reason_line(cand: dict, kept: list[dict], cfg: dict) -> str:
    top = kept[0]
    d, precision = parse_date(top["date"])
    when = d.strftime("%b %Y") if precision == "month" else f"{d.day} {d.strftime('%b')}"
    parts = [f"{top['label']}: {top['summary']} ({when})"]
    if len(kept) > 1:
        others = sorted({s["label"] for s in kept[1:]})
        parts.append("+ " + ", ".join(others))
    seg = fact(cand, "segment")
    seg_label = cfg["fit"].get("segment_labels", {}).get(seg, "segment unknown")
    country = fact(cand, "hq_country")
    parts.append(seg_label + (f", {COUNTRY_NAMES.get(country, country)}" if country else ""))
    return " · ".join(parts)


def load_seen(history: pathlib.Path | None, run_date: dt.date) -> set:
    seen = set()
    if not history or not history.exists():
        return seen
    for f in history.glob("*/scored.json"):
        data = json.load(open(f, encoding="utf-8"))
        if dt.date.fromisoformat(data["run"]["run_date"]) >= run_date:
            continue
        for acc in data["ranked"]:
            for s in acc["signals"]:
                seen.add((acc["name"].lower(), s["source_url"]))
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates")
    ap.add_argument("--config", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--territory", help="a key under geography.territories, e.g. dach")
    ap.add_argument("--history", help="folder of earlier runs, to mark signals already reported")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    data = json.load(open(args.candidates, encoding="utf-8"))
    run_date = dt.date.fromisoformat(data["run"]["run_date"])
    territory = cfg["geography"].get("territories", {}).get(args.territory) if args.territory else None
    if args.territory and territory is None:
        sys.exit(f"unknown territory '{args.territory}'")
    seen = load_seen(pathlib.Path(args.history) if args.history else None, run_date)

    ranked, filtered = [], []
    for cand in data["candidates"]:
        problems = gate_candidate(cand, run_date)
        if problems:
            filtered.append({"name": cand["name"], "bucket": "needs_verification", "reason": "; ".join(problems)})
            continue
        bucket, motion = gate_routing(cand, cfg, territory)
        if bucket:
            filtered.append({"name": cand["name"], "bucket": bucket, "reason": motion})
            continue
        sig_pts, kept, stale = score_signals(cand, cfg, run_date, seen)
        if not kept:
            why = "; ".join(f"{s['type']}: {s['dropped']}" for s in stale) or "no signals"
            filtered.append({"name": cand["name"], "bucket": "stale", "reason": why})
            continue
        fit_pts, fit_notes = score_fit(cand, cfg)
        total = round(fit_pts + sig_pts)
        tier = "A" if total >= cfg["tiers"]["A"] else "B" if total >= cfg["tiers"]["B"] else "C"
        ranked.append({
            "name": cand["name"], "website": cand.get("website"), "score": total, "tier": tier,
            "fit_points": round(fit_pts, 1), "fit_notes": fit_notes, "signal_points": round(sig_pts, 1),
            "motion": motion, "is_new": any(s["new"] for s in kept), "reason": reason_line(cand, kept, cfg),
            "signals": kept, "dropped_signals": stale, "facts": cand.get("facts", {}), "evidence": cand["evidence"],
        })

    ranked.sort(key=lambda a: (-a["score"], a["name"]))
    below = [a for a in ranked if a["score"] < cfg["report"]["min_score"]]
    for a in below:
        filtered.append({"name": a["name"], "bucket": "below_min_score", "reason": f"score {a['score']} < {cfg['report']['min_score']}"})
    ranked = [a for a in ranked if a["score"] >= cfg["report"]["min_score"]][: cfg["report"]["max_accounts"]]

    out = pathlib.Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    result = {"run": {**data["run"], "config_id": cfg["config_id"], "territory": args.territory or "all"},
              "ranked": ranked, "filtered": filtered}
    json.dump(result, open(out / "scored.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    (out / "digest.md").write_text(render_digest(result, cfg), encoding="utf-8")
    print(f"{len(ranked)} ranked, {len(filtered)} filtered -> {out}")
    return 0


def render_digest(result: dict, cfg: dict) -> str:
    run = result["run"]
    lines = [
        f"# Account digest · {run['run_date']}",
        "",
        f"Config `{run['config_id']}` · territory: {run['territory']} · "
        f"{len(result['ranked'])} ranked, {len(result['filtered'])} filtered out",
        "",
        "Score = fit (max 40) + signals (max 60). Every row links to its source; "
        "see `scored.json` for the full evidence and the arithmetic.",
        "",
        "| # | Account | Score | Tier | Motion | Why now | Source |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, a in enumerate(result["ranked"], 1):
        top = a["signals"][0]
        new = " 🆕" if a["is_new"] else ""
        lines.append(
            f"| {i} | {a['name']}{new} | {a['score']} ({a['fit_points']:g}+{a['signal_points']:g}) | {a['tier']} "
            f"| {a['motion'].replace('_', ' ')} | {a['reason']} | [{_host(top['source_url'])}]({top['source_url']}) |"
        )
    lines += ["", "## Score breakdown", ""]
    for a in result["ranked"]:
        lines.append(f"**{a['name']}**: fit {a['fit_points']:g} ({', '.join(a['fit_notes'])})")
        for s in a["signals"]:
            note = f"; {s['strength_note']}" if s.get("strength_note") else ""
            lines.append(
                f"- {s['label']} +{s['points']:g}: {s['summary']}, {s['age_days']} days old "
                f"(strength {s['strength']:g} × decay {s['decay']:g}{note}) [{_host(s['source_url'])}]({s['source_url']})"
            )
        lines.append("")
    if result["filtered"]:
        lines += ["## Filtered out", "", "| Account | Why |", "|---|---|"]
        for f in result["filtered"]:
            lines.append(f"| {f['name']} | {f['bucket'].replace('_', ' ')}: {f['reason']} |")
    return "\n".join(lines) + "\n"


def _host(url: str) -> str:
    return url.split("/")[2].removeprefix("www.") if url.count("/") >= 2 else url


if __name__ == "__main__":
    sys.exit(main())
