"""Turn the short "Before you start" notes into HTML.

Each line is one block: "## " heading, "- " list item, "> " worked example, "! " key rule,
anything else a paragraph. Lines of the same kind next to each other share one box or list.
Text is escaped first; **bold** is the only inline markup. Maths stays as $...$ for KaTeX.
"""
import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

BOLD = re.compile(r'\*\*(.+?)\*\*')
KINDS = (('## ', 'h'), ('- ', 'li'), ('> ', 'ex'), ('! ', 'rule'))


def _inline(text):
    return BOLD.sub(r'<strong>\1</strong>', escape(text.strip()))


@register.filter
def notes(text):
    blocks = []  # [kind, [lines]]
    for raw in (text or '').splitlines():
        line = raw.strip()
        if not line:
            continue
        kind = 'p'
        for prefix, k in KINDS:
            if line.startswith(prefix) or line == prefix.strip():
                kind, line = k, line[len(prefix):]
                break
        if blocks and blocks[-1][0] == kind and kind in ('li', 'ex', 'rule'):
            blocks[-1][1].append(line)
        else:
            blocks.append([kind, [line]])
    out = []
    for kind, lines in blocks:
        if kind == 'h':
            out.append(f'<h3>{_inline(lines[0])}</h3>')
        elif kind == 'li':
            out.append('<ul>' + ''.join(f'<li>{_inline(x)}</li>' for x in lines) + '</ul>')
        elif kind == 'ex':
            out.append('<div class="note-ex"><span class="note-tag"><i class="ph ph-pencil-simple-line"></i>Example</span>'
                       + ''.join(f'<p>{_inline(x)}</p>' for x in lines) + '</div>')
        elif kind == 'rule':
            out.append('<div class="note-rule"><span class="note-tag"><i class="ph-fill ph-star-four"></i>Key rule</span>'
                       + ''.join(f'<p>{_inline(x)}</p>' for x in lines) + '</div>')
        else:
            out.append(f'<p>{_inline(lines[0])}</p>')
    return mark_safe(''.join(out))
