import logging

import requests

USER_AGENT = "AtmosWeatherApp/1.0"
logger = logging.getLogger(__name__)


def _get_open_meteo(url, params):
    response = requests.get(
        url,
        params=params,
        timeout=10,
        headers={"User-Agent": USER_AGENT},
    )
    if response.status_code >= 400:
        logger.error(
            "Open-Meteo returned HTTP status code %d for %s",
            response.status_code,
            url,
        )
    response.raise_for_status()
    return response


def get_location(city, url):
    url_=url

    params={
        "name" : city,
        "count" : 1,
        "language" : "en"
    }

    response = _get_open_meteo(url_, params)
    data=response.json()
    if not isinstance(data, dict):
        raise ValueError("Geocoding response must be a JSON object.")

    results = data.get("results")
    if not results:
        return None

    if not isinstance(results, list) or not isinstance(results[0], dict):
        raise ValueError("Geocoding response contains invalid results.")

    place = results[0]
    try:
        return {
            "longitude": float(place["longitude"]),
            "latitude": float(place["latitude"]),
            "admin1": place.get("admin1"),
            "country": place.get("country"),
        }
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Geocoding result is missing coordinates.") from error


def long_lat(city,url):
    place = get_location(city, url)
    if place is None:
        return None
    return place["longitude"], place["latitude"]


def get_weather(longitude,latitude,url):
    url_=url
    params={
        "latitude" : latitude,
        "longitude" : longitude,
        "current" : "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        "temperature_unit" : "celsius",
        "wind_speed_unit" : "kmh",
        "timezone" : "auto"
    }
    response = _get_open_meteo(url_, params)
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Weather response must be a JSON object.")
    return data

geo_url= "https://geocoding-api.open-meteo.com/v1/search"

urltemp= "https://api.open-meteo.com/v1/forecast"

def main():
    while True :
        print("To exit or Application Press Enter!")
        city=input("Enter your choosen city: ").lower()
        coords=long_lat(city,geo_url)
        if city=="":
            print("----Thankyou for choosing our Application----")
            break
        
        if coords is None:
                print("City not found!")
        else:
            lon, lat=coords
            data = get_weather(lon,lat,urltemp)
            temp=data["current"]["temperature_2m"]
            humi=data["current"]["relative_humidity_2m"]
            weather_type=data["current"]["weather_code"]
            if weather_type==0:
                weather_desc="Clear Sky!"
            elif weather_type==1:
                weather_desc="Mainly clear"
            elif weather_type==45 or  weather_type==48:
                weather_desc="Fog"
            else:
                weather_desc="Unable to determine!"
            Wind_=data["current"]["wind_speed_10m"]

            print("==========Weather Application=========")

            print(f"City: {city.title()}")
            print(f"Temperature: {temp}")
            print(f"Weather: {weather_desc}*C")
            print(f"Humidity: {humi}%")
            print(f"Wind speed: {Wind_}km/h")

            print("=======================================")

if __name__=="__main__":
    main()