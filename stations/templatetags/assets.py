from functools import lru_cache
from django import template
from django.contrib.staticfiles import finders
from django.utils.safestring import mark_safe
register = template.Library()

@lru_cache(maxsize=None)
def _read(path):
    f = finders.find(path)
    return open(f, encoding='utf-8').read() if f else ''

@register.simple_tag
def inline(path):
    """Embed a static CSS/JS file straight into the page so nothing depends on static-file hosting."""
    return mark_safe(_read(path))
