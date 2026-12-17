---
name: account-finder
description: Finds accounts with fresh buying signals (funding rounds, grants, new data/AI leaders, AI job postings, AI partnerships) that match an ICP config, and ranks them with a sourced one-line reason each. Use for daily or weekly prospecting, "who should I reach out to", or building a target list. Works with any ICP file in config/.
---

# Account finder

You research. A script scores. You never assign a score, a tier or a rank yourself, and you
never state a fact you can't link to a public page.

## Inputs

- **ICP config**: default `config/icp.emea-life-sciences.yaml`. Read it first. It sets the
  territory, segments, signal types, freshness windows, sources, exclusions and known customers.
- **Territory** (optional): a key under `geography.territories`, such as `dach` or `uki`.
- **History** (optional): the folder of earlier runs, so already-reported signals aren't flagged as new.
- **Run date**: today, unless the user gives one.

## Steps

1. **Read the config.** Note every signal type and its `freshness_days`. A signal older than its
   window is worthless today, so don't spend searches on it.

2. **Research each signal type.** Use the sources listed under `sources:` in the config and the
   query patterns in `references/research-playbook.md`. Search each signal type on its own; a
   combined query returns shallow results. Aim for 12 to 25 candidates. Prefer primary sources
   (the company's release, the official grant list) and use aggregators to discover, then confirm.

3. **Write `candidates.json`** in the run folder, in the format in `references/candidate-format.md`.
   For every fact and every signal:
   - add an evidence record with the URL, publisher, published date, and a **verbatim** excerpt of
     3 to 25 words that shows the claim;
   - pick `segment` only from the config's `segment_points` keys, and only if a source supports it;
   - leave a fact `null` when no source states it. Never estimate headcount, stage or country;
     a null scores zero and the brief skill can look again later;
   - set `parent_company` when a source names one, because exclusions depend on it;
   - for a signal dated only to a month, write `YYYY-MM`;
   - for funding disclosed late, use the disclosure date and add `"date_basis": "disclosed"`.

4. **Run the gate**:
   `python scripts/evidence_gate.py <run>/candidates.json`
   For each problem, either find a real source and fix the record, or set the value to null.
   Never "fix" a problem by rewording an excerpt that isn't on the page. Candidates that still
   fail are fine: the scorer lists them under "needs verification" with the reason.

5. **Score**:
   `python scripts/score_accounts.py <run>/candidates.json --config <icp.yaml> --out-dir <run> [--territory dach] [--history runs/]`
   This writes `scored.json` (the input for the research-brief skill) and `digest.md`.

6. **Report.** Show the ranked table from `digest.md` and one line on what was filtered out and why
   (for example: "2 stale, 1 excluded as an Alphabet affiliate, 1 needs an HQ source").
   Then point out the single most actionable account and why, in one or two sentences.
   Don't restate scores the digest already shows.

## Scheduled (daily) mode

When the run comes from a schedule, nobody is there to answer questions:

- write to `runs/<YYYY-MM-DD>/` and pass `--history runs/`;
- report only accounts marked new (🆕), in at most 5 lines;
- if nothing new cleared the minimum score, say so in one line and stop;
- don't change the config, and don't contact anyone.

## Rules that don't bend

- No LinkedIn personal profiles, scraped personal data, or pages behind a login, as sources.
- No AI-generated summary as a source; find the page it summarised.
- A job posting with no visible date is rejected, not guessed.
- Accounts on `known_relationships` aren't dropped: they're routed to an `expansion` motion.

## Hand-off

`scored.json` is the contract for the next skill. Each ranked account carries its facts, signals and
evidence with ids, so the research brief can build on them without re-searching what is already sourced.
