import os
import unittest
from unittest.mock import Mock, patch

import requests

import app as weather_app
from weatherApplication import (
    MalformedWeatherResponseError,
    MissingAPIKeyError,
    get_weather,
)


SAMPLE_RESPONSE = {
    "location": {
        "name": "Paris",
        "region": "Ile-de-France",
        "country": "France",
        "tz_id": "Europe/Paris",
        "localtime": "2025-03-20 14:25",
    },
    "current": {
        "temp_c": 18.5,
        "temp_f": 65.3,
        "humidity": 50,
        "wind_kph": 12.4,
        "condition": {"text": "Partly cloudy"},
        "is_day": 1,
    },
}


class WeatherProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {"WEATHER_API_KEY": "test-key"})
    @patch("weatherApplication.requests.get")
    def test_weatherapi_request_uses_key_and_custom_user_agent(self, mock_get):
        response = Mock(status_code=200)
        response.json.return_value = SAMPLE_RESPONSE
        mock_get.return_value = response

        result = get_weather("Paris")

        self.assertEqual(result, SAMPLE_RESPONSE)
        self.assertEqual(mock_get.call_args.args[0], "https://api.weatherapi.com/v1/current.json")
        self.assertEqual(
            mock_get.call_args.kwargs["params"],
            {"key": "test-key", "q": "Paris", "aqi": "no"},
        )
        self.assertEqual(
            mock_get.call_args.kwargs["headers"],
            {"User-Agent": "AtmosWeatherApp/1.0"},
        )
        self.assertEqual(mock_get.call_args.kwargs["timeout"], 15)

    @patch.dict(os.environ, {"WEATHER_API_KEY": "test-key"})
    @patch("weatherApplication.requests.get")
    def test_timeout_retries_once_and_succeeds(self, mock_get):
        response = Mock(status_code=200)
        response.json.return_value = SAMPLE_RESPONSE
        mock_get.side_effect = [requests.Timeout, response]

        result = get_weather("Paris")

        self.assertEqual(result, SAMPLE_RESPONSE)
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(
            [call.kwargs["timeout"] for call in mock_get.call_args_list],
            [15, 15],
        )

    @patch.dict(os.environ, {"WEATHER_API_KEY": "test-key"})
    @patch("weatherApplication.requests.get", side_effect=requests.Timeout)
    def test_second_timeout_is_propagated_without_more_retries(self, mock_get):
        with self.assertRaises(requests.Timeout):
            get_weather("Paris")

        self.assertEqual(mock_get.call_count, 2)

    @patch.dict(os.environ, {}, clear=True)
    @patch("weatherApplication.requests.get")
    def test_missing_api_key_fails_before_network_request(self, mock_get):
        with self.assertRaises(MissingAPIKeyError):
            get_weather("Paris")

        mock_get.assert_not_called()

    @patch.dict(os.environ, {"WEATHER_API_KEY": "test-key"})
    @patch("weatherApplication.requests.get")
    def test_invalid_city_maps_to_404_and_logs_exact_status(self, mock_get):
        response = Mock(status_code=400)
        response.json.return_value = {"error": {"code": 1006, "message": "No location found"}}
        mock_get.return_value = response
        client = weather_app.app.test_client()

        with self.assertLogs("weatherApplication", level="ERROR") as captured:
            result = client.post("/api/weather", json={"city": "NotARealCity"})

        self.assertEqual(result.status_code, 404)
        self.assertIn("HTTP status code 400", captured.output[0])

    @patch("app.get_weather", return_value=SAMPLE_RESPONSE)
    def test_api_payload_preserves_frontend_contract(self, mock_get_weather):
        result = weather_app.app.test_client().post(
            "/api/weather",
            json={"city": "Paris"},
        )

        self.assertEqual(result.status_code, 200)
        payload = result.get_json()
        self.assertEqual(payload["city"], "Paris")
        self.assertEqual(payload["metrics"][0]["temperature_celsius"], 18.5)
        self.assertEqual(payload["metrics"][0]["temperature_fahrenheit"], 65.3)
        self.assertEqual(payload["metrics"][1]["value"], "50%")
        self.assertEqual(payload["metrics"][2]["value"], "12.4 km/h")
        self.assertEqual(payload["metrics"][3]["value"], "Partly cloudy")
        self.assertEqual(payload["place_info"]["region"], "Ile-de-France")
        self.assertEqual(payload["place_info"]["country"], "France")
        self.assertEqual(payload["place_info"]["local_time"], "2:25 PM")
        self.assertEqual(payload["place_info"]["timezone"], "Europe/Paris")
        self.assertTrue(payload["place_info"]["is_day"])
        self.assertEqual(payload["place_info"]["day_period"], "Daytime")
        mock_get_weather.assert_called_once_with("Paris")

    @patch("app.get_weather", side_effect=requests.Timeout)
    def test_timeout_maps_to_gateway_timeout(self, _mock_get_weather):
        result = weather_app.app.test_client().post(
            "/api/weather",
            json={"city": "Paris"},
        )

        self.assertEqual(result.status_code, 504)
        self.assertIn("timed out", result.get_json()["error"])

    @patch("app.get_weather", side_effect=requests.ConnectionError)
    def test_connection_error_maps_to_service_unavailable(self, _mock_get_weather):
        result = weather_app.app.test_client().post(
            "/api/weather",
            json={"city": "Paris"},
        )

        self.assertEqual(result.status_code, 503)
        self.assertIn("unavailable", result.get_json()["error"])

    @patch("app.get_weather", side_effect=MissingAPIKeyError)
    def test_missing_api_key_maps_to_configuration_error(self, _mock_get_weather):
        result = weather_app.app.test_client().post(
            "/api/weather",
            json={"city": "Paris"},
        )

        self.assertEqual(result.status_code, 503)
        self.assertIn("credentials", result.get_json()["error"])

    @patch.dict(os.environ, {"WEATHER_API_KEY": "test-key"})
    @patch("weatherApplication.requests.get")
    def test_malformed_json_is_reported(self, mock_get):
        response = Mock(status_code=200)
        response.json.side_effect = ValueError("invalid JSON")
        mock_get.return_value = response

        with self.assertRaises(MalformedWeatherResponseError):
            get_weather("Paris")


if __name__ == "__main__":
    unittest.main()
