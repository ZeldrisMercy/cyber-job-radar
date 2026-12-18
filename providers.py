"""Provider-specific mapping. Discard free text after classification."""
import json
import re


def lever(slug, get):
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
            sections = [v.get('content') for v in j.get('lists') or [] if isinstance(v, dict)]
            description = ' '.join(filter(None, [j.get('descriptionPlain'), *sections, j.get('additionalPlain')]))
            yield (j['id'], j['text'], j['hostedUrl'], j['categories'].get('location'),
                   description, j.get('workplaceType'))
        if len(seen) == before:
            raise ValueError("pagination")
        if len(seen) - before != len(page):
            print(json.dumps(dict(board=slug, warning="overlapping_pages", offset=offset)))
    raise ValueError("page budget")


def greenhouse(slug, get):
    url = f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs'
    try:
        data = get(url + '?content=true')
    except ValueError as exc:
        if str(exc) != 'oversize':
            raise
        data = get(url)
    if data['meta']['total'] != len(data['jobs']):
        raise ValueError("partial")
    for j in data['jobs']:
        yield j['id'], j['title'], j['absolute_url'], j['location']['name'], j.get('content'), ''


def ashby(slug, get):
    data = get(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')
    for j in data['jobs']:
        if j['isListed'] is True:
            mode = 'remote' if j.get('isRemote') is True else j.get('workplaceType')
            yield (j.get('id') or j['jobUrl'], j['title'], j['jobUrl'], j.get('location'),
                   j.get('descriptionPlain'), mode)


ADAPTERS = {'ashby': ashby, 'greenhouse': greenhouse, 'lever': lever}


def collect(provider, slug, get):
    if not re.fullmatch('[a-zA-Z0-9_-]+', slug):
        raise ValueError("slug")
    yield from ADAPTERS[provider](slug, get)
