# Daily scheduled run

Paste this as the prompt of a daily scheduled task. Each run starts fresh, so the prompt is complete on its own.

```text
Use the account-finder skill in the signal-to-pipeline repo.
Config: config/icp.emea-life-sciences.yaml. Territory: all. Run date: today.
Write to runs/<today>/ and pass --history runs/ to the scorer.
Report only accounts marked new, at most 5 lines, each with its one-line reason and source link.
If nothing new clears the minimum score, reply with one line saying so.
Do not edit the config and do not contact anyone.
```

Suggested time: early morning in the territory's time zone, so the digest is waiting before the first call block.
Weekend runs are low value; Monday's run catches up because freshness windows are measured in weeks.
