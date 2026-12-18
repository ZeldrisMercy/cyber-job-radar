# Cyber Job Radar

[![Scan status](https://github.com/ZeldrisMercy/cyber-job-radar/actions/workflows/pilot.yml/badge.svg)](https://github.com/ZeldrisMercy/cyber-job-radar/actions/workflows/pilot.yml)

A Python discovery pipeline for defensive security, operations and infrastructure positions. It checks selected public employer boards, records observation dates and publishes a shortlist for human review. **A successful run can have incomplete coverage.** Check the timestamp and provider status before using a shortlist.

## Review the latest run

[Priority queue](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/priority.json) · [Market sample](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/market.json) · [Recovery queue](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/recovery.json) · [Data contracts](docs/contracts.md)

Version 0.5 monitors 260 public board identifiers and ranks title matches with available description signals. Three daily scans have three conditional recovery windows. Stale links remain separate from current results. No paid API or model inference is used by the collector.

**[Open the live shortlist](https://github.com/ZeldrisMercy/cyber-job-radar/tree/data)** · Sorted by defensive security signals and seniority.

[Regional changes](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/changes.json) · [Compare possible duplicates](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/matches.json) · [Board yield and junior titles](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/sources.json)

The live view groups repeated job descriptions while keeping every application link. It flags similar priority listings for comparison. The 36-hour change log distinguishes new observations, possible reposts, changes in skill mentions and listings that reappear. A missing listing still needs verification.

Chainlink Labs currently requires a separate web search after the public API returned 404.

| File on the data branch | How to use it |
| --- | --- |
| [Health](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/health.json) | Check per-board errors, empty responses, skipped requests and unique URL counts. |
| [Brazil](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/brazil.json) | Review title or location matches for Brazil. Check city, workplace and seniority on the original listing. |
| [Remote and regional](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/remote.json) | Verify residency and hiring restrictions. A remote label alone does not establish eligibility. |
| [Other locations](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/other.json) | Inspect remaining title matches for geographic false negatives. |

All times use UTC. Scheduled start times are 01:17, 09:17 and 17:17. Delays are possible. Treat a snapshot older than 12 hours as stale. The first observation date describes this scanner's history, not the publication date. Do not infer closure from absence.

## Where coverage comes from

[Contribution by cohort](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/cohorts.json) · [Expansion evidence](docs/expansion.json) · [Daily web search plan](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/search.json)

The original 101 boards and the 159 additions are measured separately. The optional web search plan rotates across 84 Brazilian portal hosts. It tracks intended searches only. API coverage counts never include these domains.

## Run locally

Use Python 3.12 or newer. No package installation or API credentials are required.

```sh
python3 -m unittest -v
python3 radar.py
```

Run from the repository root. Exit 0 indicates all configured boards returned listings. Exit 2 signals incomplete coverage. Inspect the JSON lines on stdout for details. Local feed.json contains current listings and first/last observations by posting key. Preserve it between scans. Run `mkdir -p public-data && python3 digest.py` to build review files locally.

For offline search leads, run `python3 radar.py path/to/raw.json > leads.json` with a JSON array of [source, title, absolute URL] triples. This checks URL shape and removes repeated links. Keep inputs outside the repository. Candidate identities, applications, email and credentials do not belong in public outputs.

## Collection boundaries

- [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api) and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) use employer identifiers from boards.json. Each provider runs independently. Two consecutive HTTP 403 responses suspend further boards for that provider during the current run.
- filters.json defines bilingual title and geography hints. They intentionally favor recall. The title gate selects records for bilingual ranking. See ranking.json for weights and skill patterns. It collapses identical URLs and retains distinct requisitions. Similar ads across vendors may remain.
- Public exports include only review metadata and approved ATS destinations. A custom Greenhouse destination may be converted to a standard board link. Verify it before applying. history.json stores hashed posting keys and observation dates. Git preserves previous snapshots.
- LinkedIn, Gupy, InHire, Sólides and other supplementary sources require independent searches. The scheduled Python job does not log into portals or scrape authenticated pages.

The [original design](docs/mvp.md) describes longer-term requirements. Use [workflow logs](https://github.com/ZeldrisMercy/cyber-job-radar/actions) and health.json to evaluate current behavior.
