from django import template
from django.utils.html import format_html

from ..language import HI, display, hindi, sentence

register = template.Library()
register.filter('local_text', display)
register.filter('local_sentence', sentence)


@register.simple_tag
def tr(text):
    if hindi():
        return HI.get(text, text)
    return text.replace('&nbsp;', '\u00a0')


@register.filter
def help_local(field):
    if hindi() and field.name == 'password1':
        return format_html('<ul><li>{}</li><li>{}</li><li>{}</li><li>{}</li></ul>',
                           'पासवर्ड आपकी निजी जानकारी से मिलता-जुलता नहीं होना चाहिए।',
                           'पासवर्ड में कम से कम 8 अक्षर होने चाहिए।',
                           'बहुत आम पासवर्ड न चुनें।',
                           'पासवर्ड में केवल अंक नहीं होने चाहिए।')
    return display(field.help_text)
