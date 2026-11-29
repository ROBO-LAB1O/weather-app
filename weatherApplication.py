import logging
import os
from datetime import datetime

import requests
from dotenv import load_dotenv


load_dotenv()

WEATHER_API_URL = "https://api.weatherapi.com/v1/current.json"
USER_AGENT = "AtmosWeatherApp/1.0"
logger = logging.getLogger(__name__)


class WeatherAPIError(Exception):
    pass


class CityNotFoundError(WeatherAPIError):
    pass


class MissingAPIKeyError(WeatherAPIError):
    pass


class MalformedWeatherResponseError(WeatherAPIError):
    pass


def get_weather(city, url=WEATHER_API_URL):
    api_key = os.getenv("WEATHER_API_KEY")
    if not api_key or not api_key.strip():
        raise MissingAPIKeyError("WEATHER_API_KEY is not configured.")

    params = {
        "key": api_key.strip(),
        "q": city,
        "aqi": "no",
    }
    for attempt in range(2):
        try:
            response = requests.get(
                url,
                params=params,
                timeout=15,
                headers={"User-Agent": USER_AGENT},
            )
            break
        except requests.exceptions.Timeout:
            if attempt == 1:
                raise
    if response.status_code >= 400:
        logger.error(
            "WeatherAPI.com returned HTTP status code %d",
            response.status_code,
        )

    try:
        data = response.json()
    except ValueError as error:
        raise MalformedWeatherResponseError(
            "WeatherAPI.com returned malformed JSON."
        ) from error

    if not isinstance(data, dict):
        raise MalformedWeatherResponseError(
            "WeatherAPI.com response must be a JSON object."
        )

    provider_error = data.get("error")
    if response.status_code < 400 and provider_error is not None:
        logger.error(
            "WeatherAPI.com returned HTTP status code %d",
            response.status_code,
        )
    if provider_error is not None:
        if not isinstance(provider_error, dict):
            raise MalformedWeatherResponseError(
                "WeatherAPI.com returned an invalid error response."
            )
        error_code = provider_error.get("code")
        if response.status_code == 404 or error_code == 1006:
            raise CityNotFoundError("No matching city was found.")
        if error_code in (1002, 2006):
            raise MissingAPIKeyError("WeatherAPI.com rejected the API key.")
    if response.status_code >= 400:
        raise WeatherAPIError(
            f"WeatherAPI.com request failed with HTTP status {response.status_code}."
        )

    location = data.get("location")
    current = data.get("current")
    if not isinstance(location, dict) or not isinstance(current, dict):
        raise MalformedWeatherResponseError(
            "WeatherAPI.com response is missing location or current weather data."
        )

    return data


def main():
    while True:
        print("To exit the application, press Enter.")
        city = input("Enter your chosen city: ").strip()
        if not city:
            print("Thank you for choosing our application.")
            break

        try:
            data = get_weather(city)
        except CityNotFoundError:
            print("City not found!")
            continue
        except MissingAPIKeyError:
            print("WeatherAPI key is missing or invalid. Configure WEATHER_API_KEY in .env.")
            continue
        except requests.Timeout:
            print("The weather request timed out. Please try again.")
            continue
        except requests.RequestException:
            print("The weather service is unavailable. Please try again.")
            continue
        except WeatherAPIError as error:
            print(f"Could not read the weather response: {error}")
            continue

        location = data["location"]
        current = data["current"]
        local_time = datetime.fromisoformat(location["localtime"].replace(" ", "T"))
        print("========== Weather Application ==========")
        print(f"City: {location['name']}")
        print(f"Country: {location['country']}")
        print(f"Local time: {local_time.strftime('%I:%M %p').lstrip('0')}")
        print(f"Temperature: {current['temp_c']}°C / {current['temp_f']}°F")
        print(f"Weather: {current['condition']['text']}")
        print(f"Humidity: {current['humidity']}%")
        print(f"Wind speed: {current['wind_kph']} km/h")
        print("==========================================")


if __name__ == "__main__":
    main()
