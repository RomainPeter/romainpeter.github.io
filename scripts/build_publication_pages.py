"""Generate one source-linked Quarto page for each catalogue publication."""
from html import escape
from pathlib import Path
import json
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
items = json.loads((ROOT / 'data/publications.json').read_text())
out_dir = ROOT / 'publications'
out_dir.mkdir(exist_ok=True)
seo_dir = out_dir / 'seo'
seo_dir.mkdir(exist_ok=True)


def slugify(value):
    value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode('ascii').lower()
    return re.sub(r'[^a-z0-9]+', '-', value).strip('-')


def bib_escape(value):
    return str(value).replace('&', r'\&').replace('%', r'\%')


def bibtex(item):
    kind = item.get('kind')
    if kind in {'Article', 'Étude critique', 'Compte rendu', 'Billet de recherche'} and item.get('journal_title'):
        entry_type = 'article'
    elif item.get('booktitle'):
        entry_type = 'incollection'
    else:
        entry_type = 'misc'
    fields = {'author': 'Peter, Romain', 'title': item['title']}
    if item.get('year'):
        fields['year'] = str(item['year'])
    if item.get('doi'):
        fields['doi'] = item['doi']
    if item.get('journal_title'):
        fields['journal'] = item['journal_title']
    if item.get('volume'):
        fields['volume'] = item['volume']
    if item.get('issue'):
        fields['number'] = item['issue']
    if item.get('pages'):
        fields['pages'] = item['pages'].replace('-', '--')
    if item.get('booktitle'):
        fields['booktitle'] = item['booktitle']
    if item.get('publisher'):
        fields['publisher'] = item['publisher']
    if item.get('location'):
        fields['address'] = item['location']
    fields['note'] = item['citation']
    return '@' + entry_type + '{peter-' + item['id'] + ',\n' + ',\n'.join(
        '  ' + key + ' = {' + bib_escape(value) + '}' for key, value in fields.items()
    ) + '\n}'


def qmd_string(value):
    return json.dumps(str(value), ensure_ascii=False)


def render_piece(source, item):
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
        piece = escape(source[start:end])
        if any(a <= start and end <= b for a, b in ranges):
            piece = '<em>' + piece + '</em>'
        rendered.append(piece)
    return ''.join(rendered)


def source_link(url):
    if url.startswith(('https://', 'http://', 'mailto:')):
        return url
    return '../' + url.lstrip('/')


def make_page(item, related):
    slug = slugify(item['title'])
    filename = f"{item['id']}-{slug}.qmd"
    canonical = f"https://romainpeter.github.io/publications/{filename[:-4]}.html"
    description = item.get('abstract') or item.get('description') or item['citation']
    author = {
        '@type': 'Person',
        'name': 'Romain Peter',
        'url': 'https://romainpeter.github.io/',
        'affiliation': {
            '@type': 'Organization',
            'name': 'Centre de recherches en philosophie allemande et contemporaine',
            'alternateName': 'CRePhAC',
            'url': 'https://philo.unistra.fr/recherche/centre-de-recherches-en-philosophie-allemande-et-contemporaine-crephac-ur-2326/',
            'identifier': {
                '@type': 'PropertyValue', 'propertyID': 'Unité de recherche', 'value': 'UR 2326'
            },
            'parentOrganization': {
                '@type': 'CollegeOrUniversity',
                'name': 'Université de Strasbourg',
                'url': 'https://www.unistra.fr/'
            }
        },
        'sameAs': [
            'https://orcid.org/0009-0000-6576-4835',
            'https://cv.hal.science/romain-peter',
            'https://philpeople.org/profiles/romain-peter',
        ],
    }
    record_type = 'ScholarlyArticle' if item.get('kind') in {
        'Article', 'Étude critique', 'Compte rendu', 'Billet de recherche'
    } else 'CreativeWork'
    schema = {
        '@context': 'https://schema.org',
        '@type': record_type,
        'name': item['title'],
        'author': author,
        'url': canonical,
    }
    if item.get('publication_date') or item.get('year'):
        schema['datePublished'] = item.get('publication_date') or str(item['year'])
    if item.get('doi'):
        schema['identifier'] = {
            '@type': 'PropertyValue', 'propertyID': 'DOI', 'value': item['doi']
        }
        schema['sameAs'] = 'https://doi.org/' + item['doi']

    citation_meta = [
        '<meta name="citation_title" content="' + escape(item['title'], quote=True) + '">',
        '<meta name="citation_author" content="Romain Peter">',
    ]
    if item.get('year'):
        publication_date = item.get('publication_date') or str(item['year'])
        citation_meta.append('<meta name="citation_publication_date" content="' + escape(publication_date, quote=True) + '">')
    elif item.get('publication_date'):
        citation_meta.append('<meta name="citation_publication_date" content="' + escape(item['publication_date'], quote=True) + '">')
    if item.get('doi'):
        citation_meta.append('<meta name="citation_doi" content="' + escape(item['doi'], quote=True) + '">')
    if item.get('journal_title'):
        citation_meta.append('<meta name="citation_journal_title" content="' + escape(item['journal_title'], quote=True) + '">')
    if item.get('volume'):
        citation_meta.append('<meta name="citation_volume" content="' + escape(item['volume'], quote=True) + '">')
    if item.get('issue'):
        citation_meta.append('<meta name="citation_issue" content="' + escape(item['issue'], quote=True) + '">')
    if item.get('pages'):
        page_match = re.fullmatch(r'\s*(\d+)\s*[-–—]\s*(\d+)\s*', item['pages'])
        if page_match:
            citation_meta.append('<meta name="citation_firstpage" content="' + page_match.group(1) + '">')
            citation_meta.append('<meta name="citation_lastpage" content="' + page_match.group(2) + '">')
    if item.get('publisher'):
        citation_meta.append('<meta name="citation_publisher" content="' + escape(item['publisher'], quote=True) + '">')
    if item.get('booktitle'):
        citation_meta.append('<meta name="citation_inbook_title" content="' + escape(item['booktitle'], quote=True) + '">')
    for doc in item.get('documents', []):
        url = doc.get('url', '')
        if doc.get('full_text') is True and url.lower().split('?', 1)[0].endswith('.pdf'):
            absolute_url = url if url.startswith(('https://', 'http://')) else 'https://romainpeter.github.io/' + url.lstrip('/')
            citation_meta.append('<meta name="citation_pdf_url" content="' + escape(absolute_url, quote=True) + '">')
            break
    head_path = seo_dir / (item['id'] + '.html')
    head_path.write_text('\n'.join(citation_meta) + '\n')

    lines = [
        '---',
        'title: ' + qmd_string(item['title']),
        'description: ' + qmd_string(description),
        'lang: fr',
        'format:',
        '  html:',
        '    include-in-header: seo/' + item['id'] + '.html',
    ]
    if item.get('year'):
        lines.append('date: ' + qmd_string(item['year']))
    lines += [
        'toc: false',
        'body-classes: publication-record',
        '---',
        '',
        ':::: {.profile-band}',
        '![Portrait de Romain Peter](../assets/profile/romain-peter-640x640.jpg){.profile-photo}',
        '',
        '::: {.profile-copy}',
        '::: {.profile-name}',
        'Romain PETER',
        ':::',
        '',
        '::: {.profile-credentials}',
        'Docteur en philosophie · Philosophie des mathématiques, histoire des sciences, phénoménologie<br>Chercheur associé au <a href="https://philo.unistra.fr/recherche/centre-de-recherches-en-philosophie-allemande-et-contemporaine-crephac-ur-2326/">CRePhAC (UR 2326)</a>, Université de Strasbourg<br>Professeur certifié de philosophie',
        ':::',
        '',
        '::: {.profile-links}',
        '[ORCID 0009-0000-6576-4835](https://orcid.org/0009-0000-6576-4835) [HAL](https://cv.hal.science/romain-peter) [PhilPapers](https://philpeople.org/profiles/romain-peter) [PMA](https://philosophyofmath.org/directory/romain-peter)',
        ':::',
        ':::',
        '::::',
        '',
        '::: {.site-header}',
        '::: {.site-nav role="navigation" aria-label="Sections"}',
        '[Publications](../index.html) [Thèse](../these.html) [Archives](../archives.html) [English](../en.html)',
        ':::',
        ':::',
        '',
        '## Référence bibliographique',
        '',
        '```{=html}',
        '<p class="full-citation">' + render_piece(item['citation'], item) + '</p>',
        '```',
        '',
    ]
    if item.get('abstract'):
        lines += ['## Résumé', '', item['abstract'], '']
    if item.get('abstract_en'):
        lines += ['## Abstract', '', item['abstract_en'], '']

    document_links = []
    if item.get('url'):
        document_links.append(('Lire en ligne', item['url']))
    for doc in item.get('documents', []):
        record = (doc['label'], doc['url'])
        if record not in document_links:
            document_links.append(record)
    if item.get('doi'):
        doi_url = 'https://doi.org/' + item['doi']
        if not any(url == doi_url for _, url in document_links):
            document_links.insert(0, ('DOI : ' + item['doi'], doi_url))
    if document_links:
        lines += ['## Liens documentaires', '']
        lines += [f'- [{label}]({source_link(url)})' for label, url in document_links]
        lines.append('')

    lines += ['## Référence BibTeX', '', '```bibtex', bibtex(item), '```', '']
    if related:
        lines += ['## Travaux liés', '']
        lines += [f"- [{other['title']}]({other['filename']})" for other in related]
        lines.append('')
    lines += [
        '```{=html}',
        '<script type="application/ld+json">',
        json.dumps(schema, ensure_ascii=False, indent=2),
        '</script>',
        '```',
        '',
    ]
    (out_dir / filename).write_text('\n'.join(lines))
    return filename


visible_items = [
    item for item in items
    if item.get('id') != 'these-2026' and not item.get('record_url')
]
page_names = {item['id']: f"{item['id']}-{slugify(item['title'])}.html" for item in visible_items}
for item in visible_items:
    related = [
        {'title': other['title'], 'filename': page_names[other['id']]}
        for other in visible_items
        if other['id'] != item['id'] and item.get('theme')
        and other.get('theme') == item.get('theme')
    ][:5]
    make_page(item, related)

keep = {page_names[item['id']][:-5] + '.qmd' for item in visible_items}
for path in out_dir.glob('*.qmd'):
    if path.name not in keep:
        path.unlink()
keep_meta = {item['id'] + '.html' for item in visible_items}
for path in seo_dir.glob('*.html'):
    if path.name not in keep_meta:
        path.unlink()
print(f'{len(visible_items)} pages de publication générées.')
