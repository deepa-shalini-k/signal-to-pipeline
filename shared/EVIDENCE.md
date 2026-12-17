# The evidence contract

Every skill in this repo follows one rule: **the model finds facts, code decides what counts.**
A fact the model cannot link to a public source never reaches a score, a brief or an outreach draft.

## An evidence record

```json
{
  "id": "e1",
  "claim": "CatalYm closed a €140.8M Series E",
  "url": "https://www.startupresearcher.com/news/catalym-raises-140-8-million-series-e",
  "publisher": "Startup Researcher",
  "published_date": "2026-12-02",
  "retrieved_date": "2026-12-17",
  "excerpt": "CatalYm has raised €140.8 million (US$153 million) in a Series E financing round.",
  "source_type": "news"
}
```

| Field | Rule |
|---|---|
| `url` | `https://`, public, no login wall. LinkedIn profiles and scraped personal pages are not allowed. |
| `published_date` | `YYYY-MM-DD`, or `YYYY-MM` when the source gives only a month. Month-only dates are aged from the **first** day of the month, so a date is never rounded in the account's favour. |
| `excerpt` | Verbatim text from the page, 3 to 25 words. It's there so a human or `--fetch` can confirm the claim is on the page. Keep it short: it's a pointer, not a copy. |
| `source_type` | `press_release`, `news`, `grant_database`, `job_posting`, `company_site`, `regulatory`, `registry` |

## What references evidence

- **Facts** (`hq_country`, `segment`, `employee_band`, `ai_in_core_product`, `parent_company`): any non-null value needs at least one evidence id. A null value is allowed and scores zero; it is never guessed.
- **Signals** (funding, grants, leader hires, AI job postings, partnerships): at least one evidence id and a date.

## What the gate does

`evidence_gate.py` runs before scoring and before any later skill reads a record. It:

1. rejects evidence with a missing or non-https URL, a missing date, a future date, or an excerpt outside 3 to 25 words;
2. rejects any fact or signal whose evidence ids don't resolve;
3. moves a candidate that fails to `needs_verification`, with the reasons, instead of ranking it.

With `--fetch` it also downloads each page and checks that the excerpt appears on it (whitespace and case normalised). Run it on your own machine before anything goes out.

## Downstream rule

Skills 2 to 6 may only state a fact about an account if that fact carries an evidence id that passed the gate. The outreach writer cites the evidence id next to every specific claim in its draft, and a draft with an uncited specific is rejected by its own check.
