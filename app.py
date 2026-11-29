from datetime import datetime

import requests
from flask import Flask, jsonify, render_template, request

from weatherApplication import (
    CityNotFoundError,
    MissingAPIKeyError,
    WeatherAPIError,
    get_weather,
)


app = Flask(__name__)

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
        temperature_celsius = float(current["temp_c"])
        temperature_fahrenheit = float(current["temp_f"])
        humidity = float(current["humidity"])
        wind_speed = float(current["wind_kph"])
        condition = current["condition"]["text"]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("The weather response is missing current measurements.") from error

    if not isinstance(condition, str) or not condition.strip():
        raise ValueError("The weather response contains an invalid condition.")

    return (
        {
            "label": "Temperature",
            "value": f"{temperature_celsius:g}°C",
            "detail": "Current air temperature",
            "icon": "☀",
            "temperature_celsius": temperature_celsius,
            "temperature_fahrenheit": temperature_fahrenheit,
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
            "value": condition.strip(),
            "detail": "Current conditions",
            "icon": "☁",
        },
    )


def build_place_info(location, current):
    try:
        is_day = current["is_day"]
        timezone_name = location["tz_id"]
        local_time_value = location["localtime"]
    except (KeyError, TypeError) as error:
        raise ValueError("The weather response is missing local-time information.") from error

    if not isinstance(timezone_name, str) or not timezone_name:
        raise ValueError("The weather response contains an invalid timezone.")
    if is_day not in (0, 1):
        raise ValueError("The weather response contains an invalid day/night value.")
    if not isinstance(local_time_value, str):
        raise ValueError("The weather response contains an invalid local time.")

    try:
        local_time = datetime.fromisoformat(local_time_value.replace(" ", "T"))
    except ValueError as error:
        raise ValueError("The weather response contains an invalid local time.") from error

    country = location.get("country") or "Country unavailable"
    region = location.get("region") or None
    return {
        "region": region,
        "country": country,
        "local_time": local_time.strftime("%I:%M %p").lstrip("0"),
        "local_time_iso": local_time.isoformat(timespec="minutes"),
        "timezone": timezone_name,
        "is_day": is_day == 1,
        "day_period": "Daytime" if is_day == 1 else "Nighttime",
    }


def fetch_city_weather(city):
    weather_data = get_weather(city)
    location = weather_data["location"]
    current = weather_data["current"]
    return {
        "city": location["name"],
        "metrics": list(build_metrics(current)),
        "place_info": build_place_info(location, current),
        "data_label": "LIVE CONDITIONS",
        "preview_note": "Live readings from WeatherAPI.com.",
    }


def weather_error_details(error):
    if isinstance(error, CityNotFoundError):
        return "We couldn't find that city. Check the spelling and try again.", 404
    if isinstance(error, MissingAPIKeyError):
        return "Weather service credentials are not configured correctly.", 503
    if isinstance(error, requests.Timeout):
        return "The weather request timed out. Please try again.", 504
    if isinstance(error, requests.RequestException):
        return "The weather service is unavailable. Please try again.", 503
    if isinstance(error, (WeatherAPIError, KeyError, TypeError, ValueError)):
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
                metrics = result["metrics"]
                place_info = result["place_info"]
                data_label = result["data_label"]
                preview_note = result["preview_note"]
            except (
                requests.RequestException,
                WeatherAPIError,
                KeyError,
                TypeError,
                ValueError,
            ) as error:
                app.logger.error(
                    "Weather request failed for city %r (%s)",
                    city,
                    type(error).__name__,
                )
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
    except (
        requests.RequestException,
        WeatherAPIError,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        app.logger.error(
            "Weather API request failed for city %r (%s)",
            city,
            type(error).__name__,
        )
        message, status = weather_error_details(error)
        return jsonify(error=message), status

    return jsonify(result)


if __name__ == "__main__":
    app.run()
