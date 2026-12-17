# signal-to-pipeline

A chain of Claude skills that turns public buying signals into sourced, ready-to-review outreach,
built as a work sample for Anthropic's EMEA Business Development Representative role.

> Work in progress. The full case study, with sample outputs from every skill, lands when the chain is complete.

| # | Skill | Status |
|---|---|---|
| 1 | `account-finder`: ranks accounts with fresh buying signals against an ICP config | ✅ built, [sample run](samples/emea-life-sciences/2026-12-17/digest.md) |
| 2 | `account-brief`: business lines, triggers, AI maturity, personas | next |
| 3 | `use-case-mapper`: functions mapped to Claude Enterprise, Claude Code and API use cases | planned |
| 4 | `outreach-writer`: 3-touch sequence per persona, every claim cited | planned |
| 5 | `discovery-prep`: MEDDIC scorecard and AE hand-off note | stretch |
| 6 | `battlecard`: sourced competitive battlecard | stretch |

## The one rule

The model finds facts; code decides what counts. Every fact carries a public source and a verbatim
excerpt, a gate rejects anything unsourced, and scoring is a deterministic script driven by a YAML
config. See [shared/EVIDENCE.md](shared/EVIDENCE.md).

## Configs

- [`config/icp.emea-life-sciences.yaml`](config/icp.emea-life-sciences.yaml): EMEA life sciences, for Claude.

## Run it

```bash
pip install -r requirements.txt
python skills/account-finder/scripts/score_accounts.py \
  samples/emea-life-sciences/2026-12-17/candidates.json \
  --config config/icp.emea-life-sciences.yaml --out-dir /tmp/run
python -m pytest -q
```
