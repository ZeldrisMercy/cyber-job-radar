# Cyber Job Radar · Engineering checklist

Maintained on the `checklist` branch. [Source](https://github.com/ZeldrisMercy/cyber-job-radar/tree/main) · [Published metrics](https://github.com/ZeldrisMercy/cyber-job-radar/tree/data) · [Runs](https://github.com/ZeldrisMercy/cyber-job-radar/actions)

## Baseline · 2026-12-19

[Release verification](https://github.com/ZeldrisMercy/cyber-job-radar/actions/runs/50509212918) · [Implementation](https://github.com/ZeldrisMercy/cyber-job-radar/tree/785ea5b9a35bd6fd11e44e66eeb5de267a130d68)

| ID | Priority | Origin | Impact and next test |
| --- | --- | --- | --- |
| R01 | P0 | Requirement | [x] Publish aggregate data only. Inspect the current data tree after release and check the export allowlist. Historical revisions are outside this check. |
| R02 | P0 | Incident | [x] Bound retries for transient failures. See [resilience tests](test_resilience.py) and the release run. |
| R03 | P0 | Observation | [ ] Determine whether an empty board is persistent. Use consecutive snapshots to distinguish zero listings from an invalid payload or a provider outage. |
| R04 | P0 | Requirement | [ ] Measure continuity for 31 days. Compare expected runs with actual timestamps and check for stale outputs, skipped schedules and usage limits. |
| R05 | P1 | Requirement | [ ] Track coverage of Gupy, InHire, Sólides, Empregare, Pandapé and LinkedIn independently. For each provider document supported access, terms, fallback, last successful validation and empty-result behavior. Keep discovery separate from API coverage. |
| R06 | P1 | Observation | [ ] Test missed results on a fixed sample of known open positions. Track discovery, link validation, geography, duplicates and false negatives by provider. Never count an indexed link as an open role. |
| R07 | P1 | Requirement | [x] Test regional eligibility and role specificity. See [ranking regressions](test_ranking.py). |
| R08 | P1 | Requirement | [x] Preserve dated aggregate observations. See [timeline tests](test_timeline.py). |
| R09 | P1 | Proposal | [ ] Validate downstream reader behavior with stale, mixed, missing and partially successful snapshots. Check that missing data cannot appear as a zero result. |
| R10 | P2 | Requirement | [ ] Rebuild the collector on a clean Linux host and verify deterministic fixture output before adding container deployment. |
| R11 | P2 | Proposal | [ ] Simulate overlapping runs. Confirm that conflict handling preserves earlier observations with no forced push. |
| R12 | P0 | Incident | [x] Isolate malformed postings across supported provider boards. Validate partial results, last healthy counts, pagination failures and missing job transitions. |
| R13 | P1 | Proposal | [ ] Measure stale or closed indexed results on a dated, manually validated sample. Separate employer eligibility and application status from indexed visibility. |
| R14 | P1 | Observation | [x] Consider additional posting locations without combining remote work in one country with a different on-site option. |

## Dated evidence

- 2026-12-19 · R14 · Three failing fixtures reproduced the location gap before the change. [Regression tests](https://github.com/ZeldrisMercy/cyber-job-radar/blob/73e0a508a7dfdfc8de675f681bccf0142baf41ae/test_locations.py) and [production verification](https://github.com/ZeldrisMercy/cyber-job-radar/actions/runs/50519628858) passed. Contracts checked against [Lever](https://github.com/lever/postings-api) and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api).
- 2026-12-19 · R06/R13 · Separate indexed links, explicit closures, application controls, access failures and confirmed eligibility. Never estimate recall from unverified search results.

- 2026-12-19 · R12 · One malformed title in an Ashby fixture discarded both valid neighbors. Version 0.7.2 retains them and marks the board partial. [Five regression tests](https://github.com/ZeldrisMercy/cyber-job-radar/blob/81ad6c175774d2ef707c928d6f7f985029c11beb/test_isolation.py) cover all three providers. [Production run](https://github.com/ZeldrisMercy/cyber-job-radar/actions/runs/50512840670) passed.
- 2026-12-19 · R03/R04 · A successful workflow can still have an empty board. Keep nonempty coverage, snapshot freshness and scheduled execution separate. [GitHub scheduling documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) describes possible delays.

## Adding evidence

Use a stable ID, date, origin (requirement, observation, incident or proposal), affected component, impact, reproduction, acceptance test and evidence link. Review existing IDs first. For a repeat, append a dated note to the same ID and reopen if needed. Mark verified only when the test covers the reported failure. Keep this branch independent of production.

Public updates contain engineering details only. Check the [maintenance instructions](AGENTS.md) before adding evidence.
