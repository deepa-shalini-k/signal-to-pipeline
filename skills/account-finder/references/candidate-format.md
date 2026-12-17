# candidates.json format

One file per run. The full evidence rules are in `shared/EVIDENCE.md`.

```json
{
  "run": {"run_date": "2026-12-17", "config": "config/icp.emea-life-sciences.yaml", "searches": ["..."]},
  "candidates": [
    {
      "name": "CatalYm",
      "facts": {
        "hq_country":         {"value": "DE", "evidence": ["e2"]},
        "segment":            {"value": "clinical_stage_biotech", "evidence": ["e3"]},
        "employee_band":      {"value": null},
        "ai_in_core_product": {"value": null},
        "parent_company":     {"value": null}
      },
      "signals": [
        {
          "type": "funding_round",
          "date": "2026-12-02",
          "summary": "closed a €140.8M Series E",
          "attributes": {"amount": 140800000, "currency": "EUR", "round": "Series E"},
          "evidence": ["e1"]
        }
      ],
      "evidence": [
        {"id": "e1", "claim": "CatalYm raised a €140.8M Series E",
         "url": "https://www.startupresearcher.com/news/catalym-raises-140-8-million-series-e",
         "publisher": "Startup Researcher", "published_date": "2026-12-02", "retrieved_date": "2026-12-17",
         "excerpt": "CatalYm has raised €140.8 million (US$153 million) in a Series E financing round.",
         "source_type": "news"}
      ]
    }
  ]
}
```

## Field notes

| Field | Values |
|---|---|
| `hq_country` | ISO 3166 alpha-2 (`GB`, not `UK`) |
| `segment` | a key of `fit.segment_points` in the config |
| `employee_band` | a key of `fit.employee_band_points`, only when a source states headcount |
| `signals[].type` | a key of `signals` in the config |
| `signals[].attributes` | what the config's `strength.by` needs: `amount` + `currency`, `programme_tier`, `seniority`, `open_roles` or `partnership_kind` |
| `signals[].summary` | under 12 words, lower-case start, no adjectives the source doesn't use. It appears in the digest's reason line. |
