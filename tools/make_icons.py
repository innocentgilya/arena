"""Make the website's own small icon fonts, holding only the Phosphor icons it uses.

Run after using a new icon (it needs internet, fonttools and brotli):

    python tools/make_icons.py

It looks for icon names anywhere in the website's code, so names picked in Python count too.
"""
import io
import re
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'web/static/web/icons'
SOURCE = 'https://unpkg.com/@phosphor-icons/web@2.1.1/src'
WEIGHTS = {'regular': ('Phosphor', 'ph'), 'fill': ('Phosphor-Fill', 'ph-fill'), 'bold': ('Phosphor-Bold', 'ph-bold')}
# Kept ready for subjects added in the admin.
SUBJECTS = '''atom bank basketball book-open books briefcase calculator chart-line church cloud-sun code compass
cooking-pot cross desktop dna first-aid flask function globe globe-hemisphere-east hammer hands-praying heartbeat
house-line laptop leaf magnet map-trifold math-operations microscope money mosque music-notes paint-brush palette
pencil-ruler piano-keys plant plus-minus puzzle-piece ruler scales scroll sigma soccer-ball steering-wheel student
text-aa translate triangle tree users-three wrench'''.split()


def fetch(path):
    with urllib.request.urlopen(f'{SOURCE}/{path}') as r:
        return r.read()


def words():
    found = set(SUBJECTS)
    for folder, patterns in (('web', ('*.html', '*.js', '*.py')), ('learning', ('*.py',))):
        for pattern in patterns:
            for f in (ROOT / folder).rglob(pattern):
                if 'migrations' in f.parts or 'syllabus' in f.parts or f.name.startswith('test'):
                    continue
                text = f.read_text()
                if pattern == '*.py':  # only whole quoted names, not every word
                    found.update(re.findall(r'''['"]([a-z][a-z0-9-]+)['"]''', text))
                else:
                    found.update(re.findall(r'\bph-([a-z0-9-]+)', text))  # also one-letter names, like ph-x
                    text = re.sub(r'\bph-', ' ', text)
                    found.update(re.findall(r'''(?<![\w-])[a-z][a-z0-9-]+(?![\w-])''', text))
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wanted, css, codes = words(), [], {}
    for weight, (name, cls) in WEIGHTS.items():
        sheet = fetch(f'{weight}/style.css').decode()
        icons = dict(re.findall(rf'\.{cls}\.ph-([a-z0-9-]+):before\s*{{\s*content:\s*"\\([0-9a-f]+)"', sheet))
        use = {n: c for n, c in icons.items() if n in wanted}
        font = TTFont(io.BytesIO(fetch(f'{weight}/{name}.woff2')))
        options = subset.Options(layout_features=[], flavor='woff2', hinting=False)
        cut = subset.Subsetter(options)
        cut.populate(unicodes=[int(c, 16) for c in use.values()])
        cut.subset(font)
        font.flavor = 'woff2'
        font.save(OUT / f'{weight}.woff2')
        css.append(f'@font-face{{font-family:"{name}";src:url("{weight}.woff2") format("woff2");font-display:block}}\n'
                   f'.{cls}{{font-family:"{name}"!important;speak:never;font-style:normal;font-weight:normal;'
                   'font-variant:normal;text-transform:none;line-height:1;letter-spacing:0;'
                   '-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}')
        codes.setdefault('icons', {}).update(use)
        assert all(codes['icons'][n] == c for n, c in use.items()), 'weights disagree on a code'
        print(weight, len(use), 'icons', (OUT / f'{weight}.woff2').stat().st_size // 1024, 'KB')
    # all three weights share their codes, so one list of names is enough
    css += [f'.ph-{n}:before{{content:"\\{c}"}}' for n, c in sorted(codes['icons'].items())]
    (OUT / 'icons.css').write_text('/* Made by tools/make_icons.py from Phosphor Icons 2.1.1 (MIT). */\n' + '\n'.join(css) + '\n')


if __name__ == '__main__':
    main()
