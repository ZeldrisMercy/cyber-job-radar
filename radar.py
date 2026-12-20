"""Public board scanner and offline search result importer."""
import json
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from concurrent.futures import ThreadPoolExecutor
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from providers import collect, ADAPTERS, identifier
from ranking import classify
from intelligence import references

FILTERS = json.loads(Path(__file__).with_name("filters.json").read_text())


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def retry_delay(value):
    """Respect server cooldowns. Defer long or malformed waits to a later run."""
    try:
        seconds = int(value)
    except ValueError:
        until = parsedate_to_datetime(value)
        seconds = max(0, (until - datetime.now(timezone.utc)).total_seconds())
    if not 0 <= seconds <= 30:
        raise ValueError('defer request')
    return max(1, seconds)


def fetch(url):
    request = Request(url, headers={
        "User-Agent": "CyberJobRadar/0.7.3 (+https://github.com/ZeldrisMercy/cyber-job-radar)",
        "Accept": "application/json",
    })
    for attempt in range(3):
        started = time.monotonic()
        delay = 2 ** attempt
        try:
            with build_opener(NoRedirect).open(request, timeout=20) as r:
                body = r.read(16_000_001)
                if len(body) > 16_000_000:
                    raise ValueError("oversize")
                return json.loads(body)
        except HTTPError as e:
            e.close()
            if e.code not in (408, 429) and not 500 <= e.code < 600:
                raise
            if e.headers.get("Retry-After"):
                try:
                    delay = retry_delay(e.headers["Retry-After"])
                except (TypeError, ValueError, OverflowError):
                    raise e from None
        except (URLError, TimeoutError, IncompleteRead, ConnectionError, json.JSONDecodeError):
            pass
        if attempt < 2:
            print(json.dumps(dict(event='retry', host=urlsplit(url).hostname,
                                  attempt=attempt + 1, delay=delay,
                                  elapsed_ms=int((time.monotonic() - started) * 1000))))
            time.sleep(delay)
    raise TimeoutError("retry budget")


def item(title, url, location=None, description='', workplace=''):
    u = urlsplit(url)
    if u.scheme != 'https' or not re.fullmatch(r'[a-zA-Z0-9.-]+', u.netloc) or not title.strip():
        raise ValueError("invalid listing")
    focus = bool(re.search(FILTERS['roles'], title, re.I) and not re.search(FILTERS['exclude'], title, re.I))
    signals = classify(title, location, description, workplace) if focus else {}
    return dict(title=title.strip(), url=u._replace(fragment='').geturl(),
                location=location, focus=focus, references=references(description), **signals)


def import_links(rows):
    found, rejected = {}, 0
    for _, title, url in rows:
        # Identifiers live in the path. Tracking parameters would hide or repeat a listing.
        url = re.split(r'[?#]', url, maxsplit=1)[0]
        if re.search(r'/(job/[A-Za-z0-9_%=-]+|jobs/\d+|jobs/view/[^/]+|vaga/\d+|Detail/\d+|vaga-[^/]+_\d+|[0-9a-f-]{36}(/[^/]*)?)/?$', url):
            try:
                found[url.rstrip('/')] = item(title, url)
            except ValueError:
                rejected += 1
        else:
            rejected += 1
    if rejected:
        print(json.dumps(dict(event='import_rejected', rows=rejected)), file=sys.stderr)
    return list(found.values())


def read_board(provider, slug, get):
    batch = {}
    rejected = 0
    # Iteration errors (network, page count, pagination) invalidate the entire board.
    for row in collect(provider, slug, get):
        if (row is None or not identifier(row[0])
                or not all(isinstance(v, str) for v in row[1:3])
                or any(v is not None and not isinstance(v, str) for v in row[3:])):
            rejected += 1
            continue
        key, *fields = row
        try:
            listing = item(*fields)
        except ValueError:
            rejected += 1
            continue
        uid = f'{provider}/{slug}/{key}'
        if uid in batch and batch[uid] != listing:
            rejected += 1
            continue
        batch[uid] = listing
    if rejected and not batch:
        raise ValueError('invalid listing')
    return batch, rejected


def scan_provider(config, prior, now, get=fetch):
    history = prior.get('history', {}).copy()
    health, items = {}, {}
    for provider, boards in config.items():
        denials = 0
        deadline = time.monotonic() + FILTERS['budgets']['provider']
        # Give long paginated boards the remaining budget after normal boards.
        for slug in sorted(boards, key=lambda s: FILTERS['budgets']['overrides'].get(f'{provider}/{s}', 0)):
            print(json.dumps(dict(starting=slug)))
            board = f'{provider}/{slug}'
            if time.monotonic() >= deadline:
                health[board] = dict(status='skipped', error='RunBudget')
                continue
            if denials >= 2:
                health[board] = dict(status="skipped", error="RepeatedAccessDenial")
                continue
            started = time.monotonic()

            budget = FILTERS['budgets']
            limit = budget['overrides'].get(board, budget['board'])

            def bounded(url):
                if time.monotonic() >= deadline or time.monotonic() - started > limit:
                    raise TimeoutError("board budget")
                return get(url)

            try:
                batch, rejected = read_board(provider, slug, bounded)
                if not batch and time.monotonic() + 2 < deadline:
                    print(json.dumps(dict(event='empty_recheck', board=board)))
                    time.sleep(1)
                    batch, rejected = read_board(provider, slug, bounded)
                denials = 0
                health[board] = dict(status='ok' if batch else 'empty', count=len(batch))
                if rejected:
                    health[board].update(status='partial', rejected=rejected)
                for key, job in batch.items():
                    first = history.get(key, {}).get('first_seen', now)
                    history[key] = dict(first_seen=first, last_seen=now)
                    items[key] = dict(job, key=key, first_seen=first)
            except Exception as exc:
                if isinstance(exc, HTTPError):
                    exc.close()
                denials = denials + 1 if getattr(exc, 'code', None) == 403 else 0
                category = str(exc) if str(exc) in {
                    'page budget', 'pagination', 'schema', 'partial', 'oversize', 'invalid listing'
                } else type(exc).__name__
                health[board] = dict(status='failed', error=category, code=getattr(exc,'code',None))
            print(json.dumps(dict(board=board, **health[board])))
    return dict(generated_at=now, coverage=health, history=history, items=list(items.values()))


def scan(config, prior, now, get=fetch):
    if not config or any(key not in ADAPTERS or not isinstance(slugs, list) or
                         not slugs or len(slugs) != len(set(slugs)) or
                         any(not isinstance(s, str) or not re.fullmatch('[a-zA-Z0-9_-]+', s) for s in slugs)
                         for key, slugs in config.items()):
        raise ValueError('Invalid or duplicate provider board configuration')
    # Only different hosts run concurrently. A single worker owns each provider.
    result = dict(generated_at=now, coverage={}, history=prior.get('history', {}).copy())
    by_url = {}
    result['also_observed'] = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = []
        for provider, slugs in config.items():
            subset = {k: v for k, v in result['history'].items() if k.startswith(provider + '/')}
            tasks.append(pool.submit(scan_provider, {provider: slugs}, {'history': subset}, now, get))
        for task in tasks:
            batch = task.result()
            result['coverage'].update(batch['coverage'])
            result['history'].update(batch['history'])
            for job in batch['items']:
                if job['url'] in by_url:
                    result['also_observed'].append(job['key'])
                else:
                    by_url[job['url']] = job
    result['items'] = list(by_url.values())
    return result


if __name__ == '__main__':
    if len(sys.argv) == 2:
        print(json.dumps(import_links(json.loads(Path(sys.argv[1]).read_text())), ensure_ascii=False, indent=2))
    else:
        out = Path('feed.json')
        report = scan(json.loads(Path('boards.json').read_text()),
                      json.loads(out.read_text()) if out.exists() else {},
                      datetime.now(timezone.utc).isoformat())
        out.with_suffix('.tmp').write_text(json.dumps(report, ensure_ascii=False, indent=2))
        out.with_suffix('.tmp').replace(out)
        sys.exit(2 if any(x['status'] != 'ok' for x in report['coverage'].values()) else 0)
