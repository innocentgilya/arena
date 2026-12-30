"""Terms of use and privacy policy.

The words live in terms.txt and privacy.txt: "# " starts a section, "- " is a list item, any other
line is a numbered clause. After changing either file, change VERSION to that day's date: it is shown
on the pages and saved with every new account.
"""
from datetime import date
from pathlib import Path

VERSION = '2026-12-29'
CONTACT = 'info@studyarena.co.ke'
OPERATOR = 'Gilvasoft Company Limited'
TITLES = {'terms': 'General terms of use', 'privacy': 'Privacy policy'}


def load(name):
    """{'title', 'date', 'intro', 'sections': [{'n', 'title', 'clauses': [{'n', 'text', 'items'}]}]}"""
    intro, sections = [], []
    for line in (Path(__file__).parent / f'{name}.txt').read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith('# '):
            sections.append({'n': len(sections) + 1, 'title': line[2:], 'clauses': []})
        elif not sections:
            intro.append(line)
        elif line.startswith('- '):
            sections[-1]['clauses'][-1]['items'].append(line[2:])
        else:
            s = sections[-1]
            s['clauses'].append({'n': f"{s['n']}.{len(s['clauses']) + 1}", 'text': line, 'items': []})
    return {'title': TITLES[name], 'date': date.fromisoformat(VERSION), 'intro': intro, 'sections': sections}
