"""Provider adapters. A malformed row yields None. An invalid page raises."""
import json
import re


def identifier(value):
    return type(value) in (str, int) and bool(str(value).strip())


def postings(data):
    if not isinstance(data, dict) or not isinstance(data.get('jobs'), list):
        raise ValueError('schema')
    return data['jobs']


def locations(primary, others):
    """Retain each location as a separate component for regional checks."""
    if primary is not None and not isinstance(primary, str):
        return primary
    values = [primary]
    if isinstance(others, list):
        values.extend(x.get('location') if isinstance(x,dict) else x for x in others)
    names = dict.fromkeys(x.strip() for x in values if isinstance(x,str) and x.strip())
    return ' | '.join(names) or None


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
        overlaps = 0
        invalid = 0
        for j in page:
            if not isinstance(j, dict) or not identifier(j.get('id')):
                invalid += 1
                yield None
                continue
            if j['id'] in seen:
                overlaps += 1
                continue
            seen.add(j['id'])
            try:
                sections = [v.get('content') for v in j.get('lists') or [] if isinstance(v, dict)]
                description = ' '.join(filter(None, [j.get('descriptionPlain'), *sections, j.get('additionalPlain')]))
                categories = j.get('categories') or {}
                location = locations(categories.get('location'), categories.get('allLocations'))
            except (TypeError, AttributeError):
                yield None
                continue
            yield (j['id'], j.get('text'), j.get('hostedUrl'), location, description, j.get('workplaceType'))
        if len(seen) == before and not invalid:
            raise ValueError("pagination")
        if overlaps:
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
    jobs = postings(data)
    if data['meta']['total'] != len(jobs):
        raise ValueError("partial")
    for j in jobs:
        if not isinstance(j, dict) or not identifier(j.get('id')):
            yield None
            continue
        location = j.get('location')
        yield (j['id'], j.get('title'), j.get('absolute_url'),
               location.get('name') if isinstance(location, dict) else None, j.get('content'), '')


def ashby(slug, get):
    for j in postings(get(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')):
        if not isinstance(j, dict) or not isinstance(j.get('isListed'), bool):
            yield None
            continue
        if j['isListed']:
            mode = 'remote' if j.get('isRemote') is True else j.get('workplaceType')
            yield (j.get('id') or j.get('jobUrl'), j.get('title'), j.get('jobUrl'),
                   locations(j.get('location'), j.get('secondaryLocations')),
                   j.get('descriptionPlain'), mode)


ADAPTERS = {'ashby': ashby, 'greenhouse': greenhouse, 'lever': lever}


def collect(provider, slug, get):
    if not re.fullmatch('[a-zA-Z0-9_-]+', slug):
        raise ValueError('slug')
    yield from ADAPTERS[provider](slug, get)
