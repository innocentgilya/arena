"""{% asset 'web/app.css' %}: the static URL, plus ?v=<last change> while DEBUG is on.

Browsers keep CSS and JS from the development server and can show an old look after a change.
The changing ?v= makes them load the new file. In production the hashed file names already
change with every release, so nothing is added there.
"""
import os

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def asset(path):
    url = static(path)
    if settings.DEBUG:
        found = finders.find(path)
        if found:
            url += f'?v={int(os.path.getmtime(found))}'
    return url
