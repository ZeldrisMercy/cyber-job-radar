# Cyber Job Radar
Experimental read-only Python 3.12+ scanner. Standard library only.

Run `python3 -m unittest -v` then `python3 radar.py` from the repository root. The manual Board validation workflow runs the same commands. Exit 2 means at least one board failed or was empty. Check coverage before interpreting counts. The 24 board identifiers are research candidates, including international employers and aggregators. Brazil eligibility is unverified.

Local feed.json retains first and last observations by provider key across scans. Items reflect only the latest successful boards. Absence never proves closure. The focus flag is a title hint, not an eligibility filter. Never render returned markup or automatically follow untrusted links.

For indexed search leads run `python3 radar.py path/to/raw.json > leads.json` with a JSON array of [source, title, absolute URL] triples. This mode checks URL shape and deduplicates URLs only. Keep inputs private. No application data belongs here.

The workflow produces a one-day artifact, with no cross-run storage or scheduled publishing yet. Review host policies and publication scope before enabling persistent exports. See docs/mvp.md for the target architecture.
