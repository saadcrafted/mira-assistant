"""Weather: find the city's coordinates, then ask the weather service."""

from .. import config
from .base import Tool

GEOCODE_URL = "https://nominatim.openstreetmap.org/search"
WEATHER_URL = "https://nowcast.weathersourceapis.com/v2/points/{lat},{lon}"


def _http_get_json(url, params=None, headers=None):
    import requests

    response = requests.get(
        url, params=params, headers=headers, timeout=config.REQUEST_TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def parse_nowcast(data):
    """Turn the service's answer into text, or None if it has no weather."""
    now = data.get("nowcast") if isinstance(data, dict) else None

    if not now:
        return None

    try:
        return (
            f"Temperature: {now['temp']}°C\n"
            f"Feels like: {now['feelsLike']}°C\n"
            f"Humidity: {now['relHum']}%"
        )
    except KeyError:
        return None


def get_current_weather(city):
    city = (city or "").strip()

    if not city:
        return "Error: no city was given."

    places = _http_get_json(
        GEOCODE_URL,
        params={"q": city, "format": "jsonv2", "limit": 1},
        headers={"User-Agent": "Mira-AI-Agent/0.1"},
    )

    if not places:
        return f"Sorry, I couldn't find a city called {city}."

    data = _http_get_json(
        WEATHER_URL.format(lat=places[0]["lat"], lon=places[0]["lon"]),
        params={"fields": "popular", "unitScale": "METRIC"},
        headers={"X-API-KEY": config.get_key("WEATHER_API_KEY")},
    )

    text = parse_nowcast(data)

    if text is None:
        return "Weather data is currently unavailable."

    return f"Weather in {city}:\n{text}"


TOOLS = [
    Tool(
        name="get_current_weather",
        description="Use this whenever the user asks about the weather in a city.",
        func=get_current_weather,
        parameters={
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "The city whose weather should be retrieved.",
                }
            },
            "required": ["city"],
        },
    )
]
