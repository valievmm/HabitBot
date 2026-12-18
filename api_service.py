import json
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

WEATHER_TEXT = {
    0: "ясно", 1: "преимущественно ясно", 2: "переменная облачность",
    3: "пасмурно", 45: "туман", 48: "изморозь",
    51: "слабая морось", 53: "морось", 55: "сильная морось",
    56: "ледяная морось", 57: "сильная ледяная морось",
    61: "небольшой дождь", 63: "дождь", 65: "сильный дождь",
    66: "ледяной дождь", 67: "сильный ледяной дождь",
    71: "небольшой снег", 73: "снег", 75: "сильный снег", 77: "снежная крупа",
    80: "ливень", 81: "сильный ливень", 82: "очень сильный ливень",
    85: "снегопад", 86: "сильный снегопад",
    95: "гроза", 96: "гроза с градом", 99: "сильная гроза с градом",
}


def get_json(url, params):
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={"User-Agent": "HabitBot/1.0"},
    )
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def get_weather(city):
    try:
        place_data = get_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            {"name": city, "count": 1, "language": "ru", "format": "json"},
        )
        places = place_data.get("results", [])
        if not places:
            return f"Не удалось найти город «{city}». Проверь название и попробуй ещё раз."

        place = places[0]
        weather = get_json(
            "https://api.open-meteo.com/v1/forecast",
            {
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
                "timezone": "auto",
                "wind_speed_unit": "ms"
            },
        )["current"]
        condition = WEATHER_TEXT.get(weather["weather_code"], "погодные условия")
        return (
            f"Погода: {place['name']}, {place.get('country', '')}\n"
            f"Сейчас: {condition}\n"
            f"Температура: {weather['temperature_2m']} °C\n"
            f"Ощущается как: {weather['apparent_temperature']} °C\n"
            f"Влажность: {weather['relative_humidity_2m']}%\n"
            f"Ветер: {weather['wind_speed_10m']} м/с\n\n"
            "Данные: Open-Meteo"
        )
    except (HTTPError, URLError, TimeoutError, KeyError, ValueError):
        return "Сервис погоды сейчас недоступен. Попробуй немного позже."
