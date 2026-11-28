from datetime import datetime, timedelta, timezone

import requests
from flask import Flask, jsonify, render_template, request

from weatherApplication import get_location, get_weather, geo_url, urltemp


app = Flask(__name__)

WEATHER_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

MOCK_METRICS = (
    {
        "label": "Temperature",
        "value": "22°C",
        "detail": "Sample reading",
        "icon": "☀",
        "temperature_celsius": 22,
    },
    {"label": "Humidity", "value": "58%", "detail": "Sample reading", "icon": "◌"},
    {"label": "Wind", "value": "12 km/h", "detail": "Sample reading", "icon": "↗"},
    {"label": "Condition", "value": "Partly cloudy", "detail": "Sample reading", "icon": "☁"},
)
NO_DATA_METRICS = tuple(
    {
        **metric,
        "value": "—",
        "detail": "No reading available",
        **({"temperature_celsius": None} if metric["label"] == "Temperature" else {}),
    }
    for metric in MOCK_METRICS
)


def build_metrics(current):
    if not isinstance(current, dict):
        raise ValueError("The weather response did not contain current conditions.")

    try:
        temperature = float(current["temperature_2m"])
        humidity = float(current["relative_humidity_2m"])
        wind_speed = float(current["wind_speed_10m"])
        weather_code = int(current["weather_code"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("The weather response is missing current measurements.") from error

    condition = WEATHER_DESCRIPTIONS.get(weather_code, f"Weather code {weather_code}")
    return (
        {
            "label": "Temperature",
            "value": f"{temperature:g}°C",
            "detail": "Current air temperature",
            "icon": "☀",
            "temperature_celsius": temperature,
        },
        {
            "label": "Humidity",
            "value": f"{humidity:g}%",
            "detail": "Relative humidity",
            "icon": "◌",
        },
        {
            "label": "Wind",
            "value": f"{wind_speed:g} km/h",
            "detail": "Wind speed",
            "icon": "↗",
        },
        {
            "label": "Condition",
            "value": condition,
            "detail": "Current conditions",
            "icon": "☁",
        },
    )


def build_place_info(location, weather_data, current):
    try:
        utc_offset_seconds = weather_data["utc_offset_seconds"]
        timezone_name = weather_data["timezone"]
        is_day = current["is_day"]
    except (KeyError, TypeError) as error:
        raise ValueError("The weather response is missing local-time information.") from error

    if isinstance(utc_offset_seconds, bool) or not isinstance(utc_offset_seconds, int):
        raise ValueError("The weather response contains an invalid UTC offset.")
    if not isinstance(timezone_name, str) or not timezone_name:
        raise ValueError("The weather response contains an invalid timezone.")
    if is_day not in (0, 1):
        raise ValueError("The weather response contains an invalid day/night value.")

    local_timezone = timezone(timedelta(seconds=utc_offset_seconds))
    local_now = datetime.now(timezone.utc).astimezone(local_timezone)
    region = location.get("admin1")
    country = location.get("country") or "Country unavailable"
    return {
        "region": region,
        "country": country,
        "local_time": local_now.strftime("%I:%M %p").lstrip("0"),
        "local_time_iso": local_now.isoformat(timespec="minutes"),
        "timezone": timezone_name,
        "is_day": is_day == 1,
        "day_period": "Daytime" if is_day == 1 else "Nighttime",
    }


def fetch_city_weather(city):
    location = get_location(city, geo_url)
    if location is None:
        return None

    weather_data = get_weather(
        location["longitude"],
        location["latitude"],
        urltemp,
    )
    current = weather_data.get("current") if isinstance(weather_data, dict) else None
    return {
        "city": city,
        "metrics": list(build_metrics(current)),
        "place_info": build_place_info(location, weather_data, current),
        "data_label": "LIVE CONDITIONS",
        "preview_note": "Live readings from Open-Meteo.",
    }


def weather_error_details(error):
    if isinstance(error, requests.Timeout):
        return "The weather request timed out. Please try again.", 504
    if isinstance(error, requests.HTTPError):
        response = error.response
        if response is not None and response.status_code in (401, 403):
            return (
                "The weather provider rejected authentication. Open-Meteo normally needs no key; "
                "use a server-side .env key only if you switch to a provider that requires one.",
                502,
            )
        return "The weather provider returned an error. Please try again.", 502
    if isinstance(error, (KeyError, TypeError, ValueError)):
        return "The weather provider returned incomplete or malformed data.", 502
    return "The weather service is unavailable. Please try again.", 503


@app.route("/", methods=["GET", "POST"])
def index():
    city = request.form.get("city", "").strip() if request.method == "POST" else ""
    metrics = MOCK_METRICS
    data_label = "SAMPLE DATA"
    preview_note = "Search for a city to see its live weather."
    message = None
    place_info = None

    if request.method == "POST":
        if not city:
            message = "Enter a city to get its weather."
        else:
            try:
                result = fetch_city_weather(city)
                if result is None:
                    metrics = NO_DATA_METRICS
                    data_label = "CITY NOT FOUND"
                    preview_note = "Try another city name."
                    message = f"We couldn't find {city}. Check the spelling and try again."
                else:
                    metrics = result["metrics"]
                    place_info = result["place_info"]
                    data_label = result["data_label"]
                    preview_note = result["preview_note"]
            except (requests.RequestException, KeyError, TypeError, ValueError) as error:
                if not isinstance(error, requests.HTTPError):
                    app.logger.exception("Weather request failed for city %r", city)
                metrics = NO_DATA_METRICS
                data_label = "WEATHER UNAVAILABLE"
                preview_note = "Live readings could not be loaded."
                message, _ = weather_error_details(error)

    return render_template(
        "index.html",
        city=city or "San Francisco, CA",
        metrics=metrics,
        data_label=data_label,
        preview_note=preview_note,
        place_info=place_info,
        message=message,
    )


@app.route("/api/weather", methods=["POST"])
def api_weather():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Send a valid JSON object containing a city name."), 400

    city = payload.get("city")
    if not isinstance(city, str) or not city.strip():
        return jsonify(error="Enter a city name."), 400

    city = city.strip()
    try:
        result = fetch_city_weather(city)
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        if not isinstance(error, requests.HTTPError):
            app.logger.exception("Weather API request failed for city %r", city)
        message, status = weather_error_details(error)
        return jsonify(error=message), status

    if result is None:
        return jsonify(error=f"We couldn't find {city}. Check the spelling and try again."), 404

    return jsonify(result)


if __name__ == "__main__":
    app.run()
