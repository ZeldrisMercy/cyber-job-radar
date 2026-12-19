"""Allow only aggregate data at the public publication boundary."""
from pathlib import Path
from recovery import read
from digest import save

PUBLIC = ('schema', 'generated_at', 'sample', 'with_description', 'boards_ok',
          'boards_total', 'skills', 'tracks', 'junior_titles', 'senior_titles')


def export(folder):
    market = read(folder, 'market', {})
    save(folder / 'market.json', {key: market[key] for key in PUBLIC})
    for name in ('daily', 'cohorts', 'market'):
        if any(s in (folder / (name + '.json')).read_text() for s in ('https://', 'http://', '"url"', '"title"')):
            raise ValueError('Unexpected listing data in public export')


if __name__ == '__main__':
    export(Path('public-data'))
