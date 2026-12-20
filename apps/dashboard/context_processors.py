from django.urls import reverse


def language(request):
    target = request.get_full_path()
    if request.resolver_match and request.resolver_match.view_name in ('iot:register', 'iot:rotate'):
        target = reverse('iot:monitor')
    return {'site_language': request.LANGUAGE_CODE, 'language_return': target}
