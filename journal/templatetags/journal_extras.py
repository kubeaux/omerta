from django import template

from journal.stars import stars as _stars

register = template.Library()


@register.filter
def stars(value):
    return _stars(value)
