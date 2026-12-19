# Cyber Job Radar

[![Scan status](https://github.com/ZeldrisMercy/cyber-job-radar/actions/workflows/pilot.yml/badge.svg)](https://github.com/ZeldrisMercy/cyber-job-radar/actions/workflows/pilot.yml)

A Python pipeline for defensive security and infrastructure job research. It monitors selected public boards and measures coverage and skill mentions over time.

**[View the live dashboard on GitHub](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/README.md)** · [Methodology](docs/contracts.md) · [Run history](https://github.com/ZeldrisMercy/cyber-job-radar/actions)

## Dashboard and data boundaries

Version 0.7 renders a Markdown overview on the data branch after each published scan. It shows source health, role mix, skill mentions and the last seven daily samples. The dashboard runs inside GitHub without a separate website, external analytics, API keys or a hosted backend.

The public dashboard omits individual listings and personalized queues. **The underlying JSON feeds, ranking rules and Git history are public.** Keep private filters, saved jobs, applications and correspondence outside this repository. Changing the landing page does not restrict access to data.

Three daily scans have three conditional recovery windows. A successful workflow can have incomplete coverage. Check the timestamp and coverage before interpreting results.

All times use UTC. Scheduled start times are 01:17, 09:17 and 17:17. Delays are possible. Treat a snapshot older than 12 hours as stale. The first observation date describes this scanner's history, not the publication date. Do not infer closure from absence.

## Research history

[Monthly observations](https://github.com/ZeldrisMercy/cyber-job-radar/tree/data/timeline) · [Scan metadata for readers](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/handoff.json)

Monthly files preserve each published scan from version 0.7 onward. The initial import uses the best daily samples still available. Counts describe repeated observations, so adding daily totals would overstate unique opportunities. Keep career decisions, research notes and application records in a separate private store.

## Where coverage comes from

[Contribution by cohort](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/cohorts.json) · [Expansion evidence](docs/expansion.json) · [Daily web search plan](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/search.json)

The original 101 boards and the 159 additions are measured separately. The optional web search plan rotates across 84 Brazilian portal hosts. It tracks intended searches only. API coverage counts never include these domains.

## Run locally

Use Python 3.12 or newer. No package installation or API credentials are required.

```sh
python3 -m unittest -v
python3 radar.py
```

Run from the repository root. Exit 0 indicates all configured boards returned listings. Exit 2 signals incomplete coverage. Inspect the JSON lines on stdout for details. Local feed.json contains current listings and first/last observations by posting key. Preserve it between scans. Run `mkdir -p public-data && python3 digest.py` to build review files locally. Run `python3 dashboard.py` to preview the aggregate report or `python3 review.py` for an untracked local-review.md containing individual links.

For offline search leads, run `python3 radar.py path/to/raw.json > leads.json` with a JSON array of [source, title, absolute URL] triples. This checks URL shape and removes repeated links. Keep inputs outside the repository. Candidate identities, applications, email and credentials do not belong in public outputs.

## Collection boundaries

- [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api) and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) use employer identifiers from boards.json. Each provider runs independently. Two consecutive HTTP 403 responses suspend further boards for that provider during the current run.
- filters.json defines bilingual title and geography hints. They intentionally favor recall. The title gate selects records for bilingual ranking. See ranking.json for weights and skill patterns. It collapses identical URLs and retains distinct requisitions. Similar ads across vendors may remain.
- Public exports include only review metadata and approved ATS destinations. A custom Greenhouse destination may be converted to a standard board link. Verify it before applying. history.json stores hashed posting keys and observation dates. Git preserves previous snapshots.
- LinkedIn, Gupy, InHire, Sólides and other supplementary sources require independent searches. The scheduled Python job does not log into portals or scrape authenticated pages.

The [original design](docs/mvp.md) describes longer-term requirements. Use [workflow logs](https://github.com/ZeldrisMercy/cyber-job-radar/actions) and health.json to evaluate current behavior.
