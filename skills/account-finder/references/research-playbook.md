# Research playbook

How to find each signal, and the traps found while building this skill on real data.

## Query patterns

Replace `{month}` with the current and previous month, `{region}` with the territory.

| Signal | Queries that worked | Confirm at |
|---|---|---|
| Funding round | `European biotech raises Series {month} 2026`, `biggest biotech funding rounds {month}`, `{company} Series {X} press release` | Company release or wire service |
| Grant | `EIC Accelerator selected companies {month}`, `IHI new projects`, `Horizon Europe project {company}` | The official list (EIC publishes a PDF of selected companies with each announcement) |
| New data/AI leader | `appoints Chief AI Officer {region}`, `Chief Data Officer biotech {month}`, `Changing Faces digital hires {month}` | The company's announcement |
| AI job postings | `{company} careers machine learning`, `site:job-boards.eu.greenhouse.io {company}` | The posting itself, with a visible date |
| AI partnership | `pharma AI partnership announced {month}`, `{company} AI collaboration` | Both companies' releases |

## Judging what you find

- **Primary beats secondary.** Use round-ups (Labiotech, Fierce, pharmaphorum) to discover, then cite
  the release when you can. Keep the round-up as a second evidence record if it adds the date.
- **One signal, one date.** Use the announcement date, not the article date. If only the month is
  known, write `YYYY-MM`; the scorer ages it from the 1st, which is the conservative choice.
- **Late disclosures count once.** "Previously unreported funding" is dated on disclosure and marked
  `date_basis: disclosed`.
- **Partnership direction matters.** `deploys_ai_vendor` means the account bought AI from someone;
  `ai_platform_deal` means the account is the AI provider. Both signal AI budget, at different strengths.

## Traps found on the first real run (17 Dec 2026)

- **EIC lists can carry wrong websites.** In the text extracted from the November 2026 list, two
  companies' website column showed the same unrelated domain. Take the company name and country from the list, and the domain from the
  company's own site.
- **Expired job ads have no date.** A posting page said "has expired" and showed no posting date, so the
  signal can't be aged and the gate rejects it. That's intended.
- **A dateline isn't a headquarters.** "LONDON, Nov. 17" says where a release was issued. Look for
  "based in" or "headquartered in" before setting `hq_country`.
- **Big round, wrong motion.** A $5B round at an Alphabet company is a real event, but it's an exclusion,
  not a lead. Set `parent_company` so the scorer can route it.
- **Old news resurfaces.** Search results mix this month's news with last spring's. Check the date before
  writing the record; the scorer will drop it anyway, but it wastes a slot.
