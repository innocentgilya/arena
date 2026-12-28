"""The StudyArena fan (the crowned crane's feathers), drawn as progress.

{% fan %} is the full-colour mark. {% fan done total %} lights the feathers in step with a
level: 7 of 8 answered lights 7 feathers, and a mastered level lights them all.
"""
from django import template
from django.utils.html import format_html, format_html_join

register = template.Library()

ANGLES = (-172, -149, -125, -101.5, -78.5, -55, -31, -8)
COLOURS = ('#1769e8', '#1f86ee', '#22a3e0', '#2bbcc0', '#55c98f', '#8ed468', '#b5da52', '#d2dd47')
FEATHER = 'M126 150 C146 137 172 132 188 150 C172 168 146 163 126 150 Z'
# (unlit feather, head) on each background
TONES = {'light': ('#d5e0f5', '#101d4d'), 'dark': ('#2b3a72', '#ffffff'), 'locked': ('#d5e0f5', '#b9c8e6')}


def lit(done, total):
    """How many of the 8 feathers to light. Only a finished level lights the last one."""
    if not total or done <= 0:
        return 0
    if done >= total:
        return 8
    return max(1, min(7, round(8 * done / total)))


@register.simple_tag
def fan(done=1, total=1, tone='light', cls='', mastered=True):
    off, head = TONES[tone]
    on = 0 if tone == 'locked' else lit(done, total)
    if not mastered:
        on = min(on, 7)  # every question answered, but not enough of them right
    feathers = format_html_join('', '<path d="{}" fill="{}" transform="rotate({} 100 150)"/>', (
        (FEATHER, colour if i < on else off, angle) for i, (angle, colour) in enumerate(zip(ANGLES, COLOURS))))
    return format_html('<svg class="fan {}" viewBox="8 52 184 116" aria-hidden="true">{}'
                       '<path d="M78 156 A22 22 0 0 1 122 156 Z" fill="{}"/></svg>', cls, feathers, head)
