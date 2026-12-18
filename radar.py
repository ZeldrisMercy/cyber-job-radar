"""Public board scanner and offline search result importer."""
import json
from concurrent.futures import ThreadPoolExecutor
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request


FILTERS = json.loads(Path(__file__).with_name("filters.json").read_text())


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    request = Request(url, headers={
        "User-Agent": "CyberJobRadar/0.2 (+https://github.com/ZeldrisMercy/cyber-job-radar)",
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
                delay = int(e.headers["Retry-After"])
                if not 0 <= delay <= 30:
                    raise
        except (URLError, TimeoutError):
            pass
        if attempt < 2:
            print(json.dumps(dict(event='retry', host=urlsplit(url).hostname,
                                  attempt=attempt + 1, delay=delay,
                                  elapsed_ms=int((time.monotonic() - started) * 1000))))
            time.sleep(delay)
    raise TimeoutError("retry budget")


def collect(provider, slug, get=fetch):
    if not re.fullmatch('[a-zA-Z0-9_-]+', slug):
        raise ValueError("slug")
    if provider == 'lever':
        seen = set()
        offset = 0
        for _ in range(80):
            page = get(f'https://api.lever.co/v0/postings/{slug}?mode=json&limit=100&skip={offset}')
            if not isinstance(page, list):
                raise ValueError("schema")
            if not page:
                return
            before = len(seen)
            offset += len(page)
            for j in page:
                if j['id'] in seen:
                    continue
                seen.add(j['id'])
                yield j['id'], j['text'], j['hostedUrl'], j['categories'].get('location') or j.get('workplaceType')
            if len(seen) == before:
                raise ValueError("pagination")
            if len(seen) - before != len(page):
                print(json.dumps(dict(board=slug, warning="overlapping_pages", offset=offset)))
        raise ValueError("page budget")
    if provider == 'greenhouse':
        data = get(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs')
        if data['meta']['total'] != len(data['jobs']):
            raise ValueError("partial")
        for j in data['jobs']:
            yield j['id'], j['title'], j['absolute_url'], j['location']['name']
    elif provider == 'ashby':
        for j in get(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')['jobs']:
            if j['isListed'] is True:
                yield j.get('id') or j['jobUrl'], j['title'], j['jobUrl'], j.get('location')
    else:
        raise ValueError("provider")


def item(title, url, location=None):
    u = urlsplit(url)
    if u.scheme != 'https' or not re.fullmatch(r'[a-zA-Z0-9.-]+', u.netloc) or not title.strip():
        raise ValueError("invalid listing")
    return dict(title=title.strip(), url=u._replace(fragment='').geturl(),
                location=location, focus=bool(re.search(FILTERS['roles'], title, re.I) and not re.search(FILTERS['exclude'], title, re.I)),
                regional=bool(re.search(FILTERS['region'], f'{title} {location or ""}', re.I)))


def import_links(rows):
    found = {}
    for _, title, url in rows:
        if re.search(r'/(job/[A-Za-z0-9_%=-]+|jobs/\d+|jobs/view/[^/]+|vaga/\d+|Detail/\d+|vaga-[^/]+_\d+|[0-9a-f-]{36}(/[^/]*)?)/?$', url):
            found[url.rstrip('/')] = item(title, url)
    return list(found.values())


def scan_provider(config, prior, now, get=fetch):
    history = prior.get('history', {}).copy()
    health, items = {}, {}
    for provider, boards in config.items():
        denials = 0
        deadline = time.monotonic() + 540
        for slug in boards:
            print(json.dumps(dict(starting=slug)))
            board = f'{provider}/{slug}'
            if time.monotonic() >= deadline:
                health[board] = dict(status='skipped', error='RunBudget')
                continue
            if denials >= 2:
                health[board] = dict(status="skipped", error="RepeatedAccessDenial")
                continue
            started = time.monotonic()

            def bounded(url):
                if time.monotonic() >= deadline or time.monotonic() - started > (420 if slug == 'jobgether' else 45):
                    raise TimeoutError("board budget")
                return get(url)

            try:
                batch = {f'{board}/{key}': item(title, url, loc)
                         for key, title, url, loc in collect(provider, slug, bounded)}
                denials = 0
                health[board] = dict(status='ok' if batch else 'empty', count=len(batch))
                for key, job in batch.items():
                    first = history.get(key, {}).get('first_seen', now)
                    history[key] = dict(first_seen=first, last_seen=now)
                    items.setdefault(job['url'], dict(job, key=key, first_seen=first))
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
    # Only different hosts run concurrently. A single worker owns each provider.
    result = dict(generated_at=now, coverage={}, history=prior.get('history', {}).copy())
    by_url = {}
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
                by_url.setdefault(job['url'], job)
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
