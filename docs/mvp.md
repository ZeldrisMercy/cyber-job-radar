# Cyber Job Radar | Technical feasibility and MVP decision

**ZeldrisMercy · 2026-12-17 · Proposed v0.1 · Documentation review only**

Build a daily Python CLI that answers “Which relevant openings appeared or changed across the employers we monitor, and how fresh is the evidence?” Success depends on Brazilian employer coverage. A working HTTP client alone cannot establish that coverage. No live board tests, deployment or distribution rights review have been completed.

## 1. Source decisions

Each adapter receives a verified employer board identifier. None of these three list operations searches all employers. Start with read-only GET requests and no recruitment credentials.

| Contract | Implementation decision |
| --- | --- |
| [Greenhouse Job Board](https://docs.greenhouse.io/job-board.html) | GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true. Public GET. Use posting id, preserve internal_job_id as secondary evidence. Compare count with meta.total when present. updated_at measures edits. |
| [Lever Postings](https://github.com/lever/postings-api) | GET https://api.lever.co/v0/postings/{site}?mode=json&skip=0&limit=50. Configure EU host api.eu.lever.co explicitly. Advance by actual page length until empty. Reject repeated pages, inconsistent IDs or exhausted page budget. Use id and hostedUrl. |
| [Ashby Job Postings](https://developers.ashbyhq.com/docs/public-job-posting-api) | GET https://api.ashbyhq.com/posting-api/job-board/{board}. Require isListed=true. Suppress explicitly unlisted records immediately. Use jobUrl as fallback identity if no stable posting ID is documented. Preserve publishedAt as latest publication. |

### Brazil research backlog

The following findings apply to the cited interfaces. Other distribution agreements or employer feeds may exist.

| Provider | Evidence and next check |
| --- | --- |
| [Gupy](https://developers.gupy.io/docs/autentica%C3%A7%C3%A3o) | Documented token creation requires Premium or Enterprise. Check for a separate authorized job distribution feed. |
| [InHire](https://docs.inhire.com.br/) | Recruiting API uses JWT and tenant context. Verify whether any employer offers an explicit anonymous feed. |
| [Sólides](https://gestaoapidocs.solides.com.br/) | Gestão documents company authentication. Anonymous job discovery remains unverified. Seek a recruitment-specific contract. |
| [Empregare](https://pdv.empregare.com/api/docs/) | Job search appears in OpenAPI with Bearer authentication documented. Verify operation-level requirements and eligibility before use. |
| [Pandapé](https://sites.google.com/infojobs.com.br/swagger/in%C3%ADcio) | OAuth2 and client credentials issued through integration onboarding. Defer pending a separate public contract. |

Keep a manual directory of official career links for unsupported employers. Promote a source only after confirming allowed use, zero-cost access, documented listing scope, stable identity, pagination, limits and removal semantics. Avoid browser automation, hidden endpoints and candidate APIs. Review terms before collecting and again before redistributing metadata. Keep descriptions transient.

## 2. Coverage experiment and delivery order

1. Curate 30 employers hiring in Brazil from their official careers pages, including security providers and infrastructure teams. Record evidence URL, verification date, canonical company key, provider, region and board slug. Count unsupported employers in the denominator. Never guess slugs.
2. Verify one active board per supported provider against its visible listings on the same day. Compare IDs or URLs, counts, locations and dates. Investigate differences before enabling each board. If fewer than 10 of 30 employers are supported, prioritize authorized Brazilian feeds and keep manual discovery in the existing radar. This is a proposed planning threshold.
3. Deliver Greenhouse end to end with offline fixtures, persistence and CLI output. Add Lever and Ashby against the same tests. Enable scheduling only after a manual dry run and a successful restore test.
4. Pilot for seven days. Report monitored/target employers, complete/attempted board runs, unique eligible jobs, uncertain matches and duplicates. Review 30 matches and 30 exclusions or all available if fewer. Target 80% relevant matches and investigate every missed junior SOC role in the sample. Publish sample sizes and limitations.

## 3. Architecture and configuration

Python 3.12+, pyproject.toml, locked dependencies, httpx, standard-library tomllib and pytest. One process, one writer. Separate modules under src/cyber_job_radar.

| Boundary | Responsibility |
| --- | --- |
| config | Validate companies.toml, sources.toml and filters.toml before network access. Reject unknown keys, duplicate boards, arbitrary hosts and invalid slug characters. |
| transport / providers | Central HTTP policy. Each adapter returns normalized postings, completeness, counts and sanitized errors per board. |
| domain | Validate fields, reconcile identity, track lifecycle and classify independently of transport. Inject UTC clock for tests. |
| storage | Load versioned state, validate invariants, stage changes and publish one coherent revision. |
| export / cli | Produce deterministic UTF-8 JSON and a Markdown summary with evidence links, coverage and failures. Support scan --dry-run, scan and report. |

Proposed invocation after implementation: `python -m cyber_job_radar scan --dry-run`. Dry runs must never advance lifecycle counters. Exit 0 for complete success including zero matches, 2 for partial coverage and 1 for invalid configuration, failed persistence or total failure. Persist healthy boards before marking a partial workflow failed.

### Matching rules

Use casefolded, accent-normalized PT/EN terms with word boundaries. Preserve original titles. Prioritize junior SOC, incident response, defensive security and security analysts. Include infrastructure with security responsibilities and specialized N2 involving networks, Linux, virtualization or identity. Exclude pure help desk, N1 support, NOC and exclusively Microsoft 365/Intune roles. SOC Tier 1 remains eligible. A tool mention alone never excludes a role.

Prefer remote positions explicitly open to Brazil and hybrid or onsite roles in Belo Horizonte or Contagem. Route ambiguous remote geography, mixed duties and unclear seniority to review. Exclude explicit incompatible locations and senior-only roles. No salary floor. Emit tier, rule IDs and filter version. Reclassification must not generate a new posting event.

## 4. State, validation and identity

Use a dedicated orphan data branch with sorted JSON snapshots per board, monthly append-only JSONL events and a manifest with schema version, run ID, board health and checksums. Commit state and derived feed together. No database service. Avoid binary database churn in Git. Measure branch size monthly and reconsider SQLite on a persistent volume before history becomes costly to clone.

- Posting key = provider + region + board + native posting ID or canonical URL fallback. Store company key, title, locations, workplace mode, source URL, optional application URL, nullable source publication and modification dates, first_seen, last_seen, last_checked, misses, status and normalized content hash. Keep timestamps in UTC. Unknown publication dates stay null.
- Events carry key, type, observed time, run ID and old/new hashes. Record first observation, material edit, suspected removal, inferred closure and reopening. Bootstrap records are baseline. Preserve first_seen across reopenings. Replaying a run ID must be idempotent.
- Validate membership in the public listing, required fields and HTTPS URL syntax. Allow only reviewed destination hosts. Strip known tracking fields while preserving identity parameters. Never follow arbitrary listing links from CI. Report “listed at” separately from application availability. No claim that an application will succeed.
- Collapse exact keys. Group identical canonical posting URLs within the same company while retaining all source records. Flag similar company/title/location pairs for review. Different requisitions can share a title. Never merge solely by similarity.
- First absence from a complete scan marks missing. Infer closure after a second complete absence at least 24 hours later. A failed page, suspicious empty response after a populated run, count mismatch or malformed record freezes removals for that board. Require manual review for unexpected empty boards. Disabled boards become unmonitored. Hide stale or missing entries from fresh results and report their counts.

## 5. Operations and security

[GitHub billing](https://docs.github.com/en/actions/concepts/billing-and-usage) supports standard hosted runners at no charge for public repositories. Use ubuntu-latest, a 15-minute timeout, no paid services, no retained build artifacts and no dependency on caches for recovery. Proposed [schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) is 10:17 UTC daily, normally 07:17 São Paulo, plus workflow_dispatch. Runs can be delayed or dropped. Public schedules may be disabled after 60 inactive days. Flag a feed older than 36 hours at consumption.

- Pull requests run offline tests with read-only permissions. Pin actions by full SHA. Only trusted default-branch scheduled/manual runs may publish. Separate read-only collection from a minimal contents:write job that validates fixed paths, schema, sizes and base revision. Serialize writers, reject conflicting pushes and never force-push. Restore via revert. Missing state after initialization must fail closed.
- Enforce TLS, fixed provider hosts, no automatic redirects, bounded bodies and sequential requests per host. Start with 5 s connect, 15 s read, three attempts total for transient network errors, 408, 429 and 5xx. Use exponential backoff with jitter. Respect Retry-After or defer if outside budget. Never retry authentication errors. Treat limits as local defaults.
- Log JSON with run_id, board, attempt, HTTP status, elapsed_ms, counts and error class. Never log raw bodies, credentials or query strings. Escape Markdown and reject control characters. Treat all external text as untrusted data, including downstream AI inputs. Never interpolate it into shell commands.
- Public state contains approved minimal vacancy metadata only. Before public publication, verify redistribution terms and screen for personal data. Keep applications, notes, CVs, email and private preferences outside the public checkout in a separate private store keyed by posting key. Never pass these to Actions. Public commit history persists.

## 6. Acceptance and future interfaces

CI must cover all three provider fixtures, schema drift, unknown optional fields, pagination loops, 429 recovery, permanent 403, timeout isolation, unsafe URLs, unlisted jobs, identical titles with distinct IDs, replay, closure, reopening, stale feeds, interrupted publication and recovery from a previous revision. Include PT/EN classification cases and a test rejecting private fields in exports. Require zero false closures in failure fixtures.

Feed v1 includes schema_version, generated_at, run_id, coverage by board, warnings and items with stable key, title, company, location, dates, URL, status, tier and reason codes. Future ChatGPT integration should validate freshness and schema, join private application history locally, and keep independent Brazilian searches when coverage is incomplete. Verify actual feed access in the scheduled environment before switching. No automatic applications.

For Docker on Proxmox, reuse the CLI with a non-root process, mounted configuration and a persistent data directory. Replace the Git storage adapter with SQLite transactions if needed. Test migration by comparing keys, timestamps, event counts and feed output before cutover.
