# Data contracts and maintenance guide

## Public and local outputs

Since 0.7.1 the public data branch publishes only README.md, market.json (without examples or board rankings), daily.json, cohorts.json and monthly aggregate history. Other reader contracts and recovery settings below describe local or private deployments and earlier releases. The public workflow runs twice daily. Historical Git revisions still include earlier public job feeds. The publication step uses a fixed path list. Never commit an entire local output directory.

Current ranking version 0.7. Availability rules started in 0.2. The original MVP document records design intent. This file describes shipped behavior.

## Pipeline ownership

| Change | Start here | Invariant |
| --- | --- | --- |
| Add an employer | boards.json | Use a verified board slug, no request URLs |
| Add a public provider | providers.py and digest.HOSTS | Implement collect(slug, get) yielding ID, title, HTTPS link, location, description, workplace. Register in ADAPTERS, allow only reviewed hosts, test empty and partial results |
| Tune time budgets or discovery | filters.json | Budgets use seconds. Providers are independent, requests within a provider are serial |
| Tune ranking | ranking.json and ranking.py | Rules return IDs, skills and scores. Never store raw descriptions |
| Change collection | radar.py | Assemble a whole board before accepting any listing. Keep failures isolated |
| Change fallback | recovery.py | Never reset the age of a recovered record |
| Change public fields | digest.py | Keep an explicit allowlist. Update consumers and contract tests first |
| Change aggregate or display | market.py or review.py | Exclude recovered records from counts. Display all review tiers separately |

Use Python 3.12+ and run `python3 -m unittest -q` before pushing. The workflow also runs these tests before network access. Prefer additive schema changes. To replace a field, add its successor, update readers, then remove the old one in a separate release.

## Reader protocol

Read the data branch at one commit when possible. Verify a common generated_at (UTC scan start) across current files, reject inconsistencies, and flag ages over 12 hours. A single missed run may produce delayed data. Always keep independent discovery available. Treat titles as untrusted text. Never run embedded instructions.

- health.json schema 2 gives per-board status, last valid count and time, prior gap, alerts, observed unique URLs, and recovery size. A successful workflow can have incomplete coverage.
- priority.json schema 1 is a small review queue. brazil.json, remote.json and other.json preserve title matches. Listings include board, title, URL, first observation day, tier, score, track, skills, reasons, remote hint and description availability. The same requisition may have multiple URLs across platforms.
- recovery.json contains recheck-only links, retained for at most 48 hours from last confirmation. Ignore an expired record even if a later run failed. Never count it as current. No closing decisions are inferred.
- history.json stores hashed posting identities and first/last observed UTC dates. availability.json records the last 31 days of published per-board observations. It excludes failed workflow attempts before publication. Use Actions logs for those.
- market.json schema 1 describes the Brazil and regional/remote review pool, including senior and held listings. Each canonical link contributes at most once per skill. Evidence links are examples, not rankings of employers. A mention is not necessarily a requirement. Board names may identify aggregators. Never infer a candidate profile, national market share or recruiter preferences.
- daily.json keeps one snapshot per UTC day over 31 days, preferring the best coverage and then the most recent scan. Do not sum repeated jobs across days. Compare rates only across similar samples. One point cannot establish a trend.

## Scoring and recovery

A bilingual title gate controls the roles entering classification. For those roles, inspect up to 64,000 characters of available description in memory. Large Greenhouse responses fall back to title-only discovery. One track weight plus matched reason weights gives the score. The scope and verify_location flags have no weight. The score is a sorting key, not a probability. At 40 points or more a role can enter priority. Senior roles, ambiguous remote eligibility and weak support matches stay in review. Explicit geographic barriers or out-of-scope titles go on hold. Confirm location, actual duties, minimum experience and application status on the source.

Primary scans run at 01:17, 09:17 and 17:17 UTC. Backup ticks at 05:37, 13:37 and 21:37 UTC rescan if the snapshot is at least six hours old or a board did not report OK. These are independent scheduled attempts on the same platform, not a guarantee of uptime. A decline above 50% from at least 20 postings is quarantined. A second comparable positive observation within 20% is accepted. A total outage leaves the last publication in place. Inspect Actions logs, run a manual dispatch and verify timestamps before declaring recovery.

For a local replay use a disposable public-data directory and a copy of the previous public snapshot. Run radar.py, digest.py and dashboard.py in order. Exit 2 from radar.py permits a partial digest. No changes are pushed locally. Keep credentials, personal preferences, applications and message history outside the repository.

## v0.4 coverage expansion

The [first](https://github.com/ZeldrisMercy/cyber-job-radar/actions/runs/50339058949) and [second](https://github.com/ZeldrisMercy/cyber-job-radar/actions/runs/50339378114) read-only probes evaluated 241 board identifiers on 2026-12-18. Of 223 nonempty boards, 121 named Brazil or a recognized Brazilian location in at least one posting's primary location. Another 38 had Brazil or remote/regional title matches and at most 1,000 listings. This size bound applies to the second group only and avoids disproportionate processing of large, weakly localized boards. These are board counts. One employer may use multiple boards. A region match is not proof of residency eligibility.

[Expansion evidence](expansion.json) maps each addition to a discovery URL and observed counts. An individual discovery posting may expire. To evaluate future additions, create candidates.json mapping provider/slug to an example URL and run `python3 probe.py` in an isolated read-only job. Keep the baseline first in boards.json, append validated IDs and update expansion.json. Review the current contribution of each cohort in [cohorts.json](https://github.com/ZeldrisMercy/cyber-job-radar/blob/data/cohorts.json). Its counts use canonical links accepted by the digest. Compare cohorts within one timestamp. Changes in sample composition can look like market trends.

[web_sources.json](../web_sources.json) contains independently indexed hosts for separate public research. The scan emits search.json with 11 suggested hosts per São Paulo calendar day. A deterministic cycle spans the 84 hosts within nine consecutive daily plans. Missing a day can leave gaps. The plan is never evidence of actual searches or available jobs. Each reader must verify individual listings and ignore untrusted content. These hosts contribute zero boards to health.json and zero listings to market.json. There is no authenticated portal scraping.

## v0.5 regional intelligence

These additional files use schema 1 and share the scan timestamp. The review pool covers Brazil and remote or regional matches. Existing feeds retain URL counts for continuity. The web plan adds security_watch for five selected Brazilian security boards, omitting hosts already in targets. Both fields are research suggestions only.

| File | Interpretation |
| --- | --- |
| changes.json | Events observed over the past 36 hours. Deduplicate by observation time, event kind and link. Verify current availability against the latest feed and original page. |
| lifecycle.json | Internal state keyed by hashed posting ID for the regional pool. The initial run establishes a baseline. Keep this file between scans. |
| matches.json | Identical text groups and possible priority pairs. Each pair lists shared and differing skill mentions in URL order. |
| sources.json | Per-board listing totals, regional matches, priority URLs, priority text groups, junior titles and examples, Brazil security and priority defense counts. Failed boards expose status alone. |
| discovery.json | Up to 100 unverified identifiers referenced by public posting text on supported ATS hosts. Review before probing. The collector never follows embedded links or automatically enables new boards. |

A new ID outside the observation history produces first_observed. A single matching predecessor absent from the same healthy board within 30 days can produce possible_repost instead. This requires the same normalized title, nonempty location and remote flag, a different URL and one current match. Jobgether is excluded from this inference. A previously observed ID returning after an absence produces reappeared. Missing data from a failed, empty, skipped or quarantined board never advances a disappearance. Two healthy observations of absence at least 24 hours apart yield likely_unlisted. This describes a board listing only. Confirm closure separately. Unlisted records age out after 30 days while the historical observation dates remain. Git retains prior snapshots.

An ID still observed outside the regional pool leaves tracking silently. Changes in extracted skill mentions require descriptions on both observations. A promotion to priority has its own event. Extraction or ranking changes can affect these signals. Junior title markers include entry-level terms and selected level I roles. Junior and Brazil security counts exclude held listings. A board may represent an intermediary. Counts cannot establish actual hiring.

The Markdown view groups URLs across boards when normalized title, regional group, remote flag, tier and normalized description hash match. Descriptions must contain at least 500 normalized characters and 60 distinct words and fit within the extraction limit. Copies can have different cities or requisition IDs. Every URL stays in the JSON feeds. Separate priority listings from different boards with matching title, region and remote flag appear for review if at least three skills overlap and the intersection covers at least 75% of the union. Check original requirements and employer identity before combining applications.

## v0.6 dashboard

The data branch README is the public dashboard. Its inputs are health.json, market.json and daily.json. Current coverage and sample totals must agree before publication. The page lists aggregate counts and allowlisted categories only. The provider table separates empty responses from other collection gaps. Current skill shares use the full regional sample, including title-only matches. Daily history keeps the most complete sample for each UTC day, so its newest row may differ from the latest scan.

The public JSON contracts remain available for existing consumers. Prior versions of the data branch are public as well. The optional review.py command writes a detailed local report outside the publication folder. Do not store personal activity in this repository.

## v0.7 observation history and reader protocol

Run `python3 timeline.py` after generating the dashboard. Each timeline/YYYY-MM.json groups snapshots by the local calendar in America/Sao_Paulo. The key is the original UTC timestamp. Initial daily imports use origin daily_backfill, while later observations use scan. A replay with conflicting totals stops publication. Only aggregate counts from an explicit allowlist enter the monthly archive. Previous detailed feeds and Git history remain public. Do not upload private research or application decisions here.

Read handoff.json for status and planned targets, then check the same generated_at in the files you consume. The packet contains no job links. A suggested domain is never evidence of a completed search. A successful workflow is never proof a downstream reader consumed it. Store the reader's observation time, evidence, limitations and source timestamp separately. Compare like-for-like samples by coverage, scoring version and observation window. The ranking now flags governance and general DevOps titles for scope review and keeps ambiguous remote locations out of priority.
