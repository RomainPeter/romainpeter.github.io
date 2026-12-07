"""Build the minimal bibliography from the author's source notices."""
from html import escape
from pathlib import Path
import json
import re
import subprocess
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
items = json.loads((ROOT / 'data/publications.json').read_text())
communications = json.loads((ROOT / 'data/communications.json').read_text())
publication_ids = {item['id'] for item in items}
upcoming = [item for item in items if item.get('status') in ('a-paraitre', 'preparation')]
dated = sorted(
    (item for item in items if item not in upcoming),
    key=lambda item: (-(item.get('year') or 0), 0 if item.get('status') == 'soutenue' else 1),
)


def render_piece(source, item):
    """Escape text and mark bibliographic italic spans without altering wording."""
    ranges = []
    for term in item.get('italics', []):
        start = 0
        while True:
            pos = source.find(term, start)
            if pos < 0:
                break
            ranges.append((pos, pos + len(term)))
            start = pos + len(term)
    boundaries = {0, len(source)}
    for start, end in ranges:
        boundaries.update((start, end))
    points = sorted(boundaries)
    rendered = []
    for start, end in zip(points, points[1:]):
        segment = escape(source[start:end])
        if any(a <= start and end <= b for a, b in ranges):
            segment = '<em>' + segment + '</em>'
        rendered.append(segment)
    return ''.join(rendered)


def render_item(item):
    citation = item['citation'].removeprefix('Peter, Romain, ')
    title = item['title']
    title_start = citation.find(title)
    if title_start < 0:
        raise ValueError(f"Titre absent de la notice : {item['id']}")
    title_end = title_start + len(title)
    before, title_text, after = citation[:title_start], citation[title_start:title_end], citation[title_end:]
    if item.get('record_url'):
        url = item['record_url']
    elif item.get('id') == 'these-2026':
        url = item.get('url') or 'these.html'
    elif item.get('id') in publication_ids:
        normalized = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode('ascii').lower()
        slug = re.sub(r'[^a-z0-9]+', '-', normalized).strip('-')
        url = 'publications/' + escape(item['id'], quote=True) + '-' + slug + '.html'
    else:
        url = item.get('url') or ('https://doi.org/' + item['doi'] if item.get('doi') else None)
    rendered_title = render_piece(title_text, item)
    if url:
        rendered_title = '<a href="' + escape(url, quote=True) + '">' + rendered_title + '</a>'
    text = '<span class="pub-details">' + render_piece(before, item) + '</span>'
    text += '<span class="pub-title">' + rendered_title + '</span>'
    text += '<span class="pub-details">' + render_piece(after, item) + '</span>'
    for document in item.get('documents', []):
        text += '<span class="document-link"><a href="' + escape(document['url'], quote=True) + '">' + escape(document['label']) + '</a></span>'
    label = ' aria-label="' + escape(item.get('kind', 'Communication'), quote=True) + '"'
    return '<article class="publication" id="' + escape(item['id']) + '"' + label + '><p>' + text + '</p></article>'


rows = []
if upcoming:
    upcoming_rows = ''.join(render_item(item) for item in upcoming)
    rows.append('<section class="publication-upcoming" aria-label="À paraître"><span class="upcoming-label">À paraître</span><div class="upcoming-publications">' + upcoming_rows + '</div></section>')

groups = {}
for item in dated:
    groups.setdefault(item.get('year'), []).append(item)

for year, group_items in groups.items():
    entries = ''.join(render_item(item) for item in group_items)
    year_label = escape(str(year)) if year else ''
    rows.append('<section class="publication-year" aria-label="' + year_label + '"><span class="year">' + year_label + '</span><div class="year-publications">' + entries + '</div></section>')
(ROOT / '_catalogue.qmd').write_text('```{=html}\n<div class="publication-list">\n' + '\n'.join(rows) + '\n</div>\n```\n')

communications = sorted(communications, key=lambda item: item.get('year') or 0, reverse=True)
communication_groups = {}
for item in communications:
    communication_groups.setdefault(item.get('year'), []).append(item)
communication_rows = []
for year, group_items in communication_groups.items():
    entries = ''.join(render_item(item) for item in group_items)
    year_label = escape(str(year)) if year else ('Autres écrits' if any(item.get('kind') == 'Autre écrit' for item in group_items) else '')
    communication_rows.append('<section class="publication-year communication-year" aria-label="' + year_label + '"><span class="year">' + year_label + '</span><div class="year-publications">' + entries + '</div></section>')
(ROOT / '_communications.qmd').write_text('```{=html}\n<div class="publication-list communication-list">\n' + '\n'.join(communication_rows) + '\n</div>\n```\n')

def bib(value):
    return str(value).replace('&',r'\&').replace('%',r'\%')


records = []
for item in items:
    credit = {'editor': item['editors']} if item.get('editors') else {'author': 'Peter, Romain'}
    fields = {**credit, 'title': item['title'], 'note': item['citation']}
    if item.get('year'):
        fields['year'] = str(item['year'])
    if item.get('doi'):
        fields['doi'] = item['doi']
    records.append('@misc{peter-' + item['id'] + ',\n' + ',\n'.join('  ' + k + ' = {' + bib(v) + '}' for k, v in fields.items()) + '\n}')
(ROOT / 'assets/publications.bib').write_text('\n\n'.join(records) + '\n')
subprocess.run(['python3', str(ROOT / 'scripts/build_publication_pages.py')], check=True)
print(f'{len(items)} notices de publication et {len(communications)} communications générées.')
