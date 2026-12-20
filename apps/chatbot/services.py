import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from apps.dashboard.language import hindi


def _fallback(message, user, reason=None):
    if hindi():
        if any(term in message.lower() for term in ('मिट्टी', 'खाद', 'उर्वरक', 'soil', 'fertilizer', 'npk')):
            advice = 'खाद तय करने से पहले मिट्टी की ताज़ा जाँच कराएँ और स्थानीय कृषि विशेषज्ञ की सलाह लें। मिट्टी और उर्वरक पेज पर नाइट्रोजन, फॉस्फोरस और पोटैशियम के मान भरकर सारांश देखें।'
        elif any(term in message.lower() for term in ('पानी', 'सिंचाई', 'नमी', 'water', 'irrigat', 'moisture')):
            advice = 'फसल की अवस्था और मिट्टी की नमी देखकर सिंचाई करें। मिट्टी पहले से पानी से भरी हो तो और पानी न दें।'
        else:
            advice = 'फसल, मिट्टी, सिंचाई, खर्च और योजना के बारे में सवाल पूछें। अपने खेत के लिए स्थानीय कृषि विस्तार अधिकारी से सलाह लें।'
        state = getattr(getattr(user, 'farmer_profile', None), 'state', '')
        return 'स्थानीय मार्गदर्शन · एआई अभी उपलब्ध नहीं है। ' + advice + (f' आपका राज्य {state} है।' if state else '')
    context = f' Your saved state is {getattr(getattr(user, "farmer_profile", None), "state", "") or "not set"}.'
    msg = message.lower()
    if any(word in msg for word in ('fertilizer', 'soil', 'npk')):
        answer = (
            'For fertilizer decisions, use a current soil test and follow local extension '
            'guidance. The Soil & Fertilizer module can summarize the N-P-K values you enter.'
        )
    elif any(word in msg for word in ('water', 'irrigat', 'moisture')):
        answer = (
            'Match irrigation to crop stage and field moisture; avoid watering saturated soil. '
            'Check the Soil module for a simple moisture prompt.'
        )
    else:
        answer = (
            'I can help organise questions about crops, soil, irrigation, expenses, and planning. '
            'For field-specific advice, consult your local agricultural extension officer.'
        )
    if reason:
        answer += f' (AI provider unavailable: {reason})'
    return answer + context


def _gemini_reply(message):
    api_key = getattr(settings, 'AI_API_KEY', '') or os.getenv('AI_API_KEY', '').strip()
    if not api_key:
        return None, 'no API key configured'
    model = getattr(settings, 'AI_MODEL', 'gemini-2.0-flash')
    endpoint = (
        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
        f'?key={api_key}'
    )
    body = {
        'contents': [{'parts': [{'text': (
            'You are a careful agricultural planning assistant. Give concise, practical advice, '
            'state uncertainty, and recommend local agronomists for high-stakes decisions. '
            + ('Respond entirely in Hindi using Devanagari script. ' if hindi() else '')
            + f'User question: {message}'
        )}]}],
        'generationConfig': {'temperature': 0.3, 'maxOutputTokens': 500},
    }
    request = Request(
        endpoint,
        data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
        method='POST',
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
        text = payload['candidates'][0]['content']['parts'][0]['text'].strip()
        return text, None
    except (KeyError, IndexError, TypeError, ValueError):
        return None, 'provider returned an unexpected response'
    except (HTTPError, URLError, TimeoutError, OSError):
        return None, 'request failed'


def reply(message, user):
    """Return a provider response, with a transparent local fallback."""
    provider = getattr(settings, 'AI_PROVIDER', os.getenv('AI_PROVIDER', 'gemini')).lower()
    if provider == 'gemini':
        answer, error = _gemini_reply(message)
        if answer:
            return answer
        return _fallback(message, user, error)
    return _fallback(message, user, f'unsupported provider "{provider}"')
