import json
import os
from django.utils.formats import date_format
from apps.dashboard.language import hindi
from datetime import datetime
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

CONDITION_ICONS = {
    'clear sky': '☀️', 'few clouds': '🌤️', 'scattered clouds': '⛅',
    'broken clouds': '☁️', 'overcast clouds': '☁️', 'shower rain': '🌧️',
    'rain': '🌧️', 'light rain': '🌦️', 'moderate rain': '🌧️',
    'heavy intensity rain': '⛈️', 'thunderstorm': '⛈️', 'snow': '❄️',
    'mist': '🌫️', 'haze': '🌫️', 'fog': '🌫️', 'smoke': '🌫️',
    'drizzle': '🌦️', 'light intensity drizzle': '🌦️',
}

def _icon_for(condition):
    return CONDITION_ICONS.get(condition.lower(), '🌡️')

def _demo_weather(location):
    return {
        'location': location or 'Your farm location',
        'temperature': 28, 'feels_like': 30, 'humidity': 62,
        'rainfall': 15, 'condition': 'Partly cloudy', 'icon': '⛅',
        'wind_speed': 10, 'wind_deg': 180, 'pressure': 1012,
        'visibility': 10, 'clouds': 40,
        'sunrise': '06:15', 'sunset': '18:05',
        'source': 'demo', 'forecast': [],
        'alerts': ['Demo forecast: add OPENWEATHER_API_KEY to .env for live weather data.'],
    }

def _format_time(ts, tz_offset):
    return datetime.utcfromtimestamp(ts + tz_offset).strftime('%H:%M')

def _wind_direction(deg):
    dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
    return dirs[round(deg / 45) % 8]

def _fetch_forecast(location, api_key, tz_offset):
    query = urlencode({'q': location, 'appid': api_key, 'units': 'metric', 'cnt': 24})
    try:
        req = Request(
            f'https://api.openweathermap.org/data/2.5/forecast?{query}',
            headers={'Accept': 'application/json', 'User-Agent': 'Agri-Smart/1.0'},
        )
        with urlopen(req, timeout=8) as resp:
            data = json.load(resp)
        days = {}
        for item in data.get('list', []):
            dt = datetime.utcfromtimestamp(item['dt'] + tz_offset)
            day_key = date_format(dt, 'D d M') if hindi() else dt.strftime('%a %d %b')
            if day_key not in days and len(days) < 3:
                cond = item['weather'][0]['description']
                days[day_key] = {
                    'day': day_key,
                    'temp_high': round(item['main']['temp_max']),
                    'temp_low': round(item['main']['temp_min']),
                    'condition': cond.title(),
                    'icon': _icon_for(cond),
                    'humidity': item['main']['humidity'],
                    'wind': round(item.get('wind', {}).get('speed', 0) * 3.6),
                    'rain_chance': round(item.get('pop', 0) * 100),
                }
        return list(days.values())
    except Exception:
        return []

def get_weather(location):
    """Returns a normalised weather record; API failures always fall back explicitly."""
    api_key = os.getenv('OPENWEATHER_API_KEY', '').strip()
    if not api_key or not location:
        return _demo_weather(location)
    query = urlencode({'q': location, 'appid': api_key, 'units': 'metric'})
    try:
        request = Request(
            f'https://api.openweathermap.org/data/2.5/weather?{query}',
            headers={'Accept': 'application/json', 'User-Agent': 'Agri-Smart/1.0'},
        )
        with urlopen(request, timeout=8) as response:
            payload = json.load(response)
        main = payload['main']
        cond = payload['weather'][0]['description']
        condition = cond.title()
        rain = float(payload.get('rain', {}).get('1h', 0))
        wind = payload.get('wind', {})
        tz_offset = payload.get('timezone', 19800)
        sys_data = payload.get('sys', {})

        forecast = _fetch_forecast(location, api_key, tz_offset)

        result = {
            'location': payload['name'],
            'temperature': round(main['temp']),
            'feels_like': round(main.get('feels_like', main['temp'])),
            'humidity': main['humidity'],
            'rainfall': rain,
            'condition': condition,
            'icon': _icon_for(cond),
            'wind_speed': round(wind.get('speed', 0) * 3.6),
            'wind_deg': wind.get('deg', 0),
            'wind_dir': _wind_direction(wind.get('deg', 0)),
            'pressure': main.get('pressure', 0),
            'visibility': round(payload.get('visibility', 10000) / 1000, 1),
            'clouds': payload.get('clouds', {}).get('all', 0),
            'sunrise': _format_time(sys_data.get('sunrise', 0), tz_offset) if sys_data.get('sunrise') else '—',
            'sunset': _format_time(sys_data.get('sunset', 0), tz_offset) if sys_data.get('sunset') else '—',
            'source': 'live',
            'forecast': forecast,
            'alerts': [],
        }
        if rain > 10:
            result['alerts'].append('🌧️ Rainfall is high. Check field drainage before irrigation.')
        if result['temperature'] > 35:
            result['alerts'].append('🔥 High temperature: consider irrigation timing and crop heat protection.')
        if result['humidity'] > 85:
            result['alerts'].append('💧 Very high humidity — monitor crops for fungal disease risk.')
        if result['wind_speed'] > 40:
            result['alerts'].append('💨 Strong winds detected. Secure crop covers and check structures.')
        return result
    except (KeyError, TypeError, ValueError, HTTPError, URLError, TimeoutError, OSError):
        demo = _demo_weather(location)
        demo['alerts'] = ['Live weather could not be reached. Showing a clearly marked demo forecast.']
        return demo
