# Atmos Weather

Atmos Weather is a full-stack weather web application. Search for a location to see its current conditions, local time, and whether it is day or night.

**Live demo:** [atmos-weather-idva.onrender.com](https://atmos-weather-idva.onrender.com)

## Features

- Live weather search by city using WeatherAPI.com
- Current temperature, humidity, wind speed, and condition
- Temperature display toggle between Celsius and Fahrenheit
- Location details including region, country, local time, and day/night status
- Recent searches saved in browser `localStorage` for quick reuse
- Asynchronous searches with a loading indicator and duplicate-submit protection
- Clear error messages for empty searches, unknown cities, missing credentials, network timeouts, and invalid provider responses
- Responsive black, purple, and white interface

## Tech stack

- Python and Flask
- WeatherAPI.com for current conditions
- HTML, CSS, and JavaScript
- Gunicorn as the production WSGI server
- Render for hosting

## Run locally

1. Clone the repository and open a terminal in the project directory.
2. Create and activate a virtual environment:

   **Windows PowerShell**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the project dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Create a `.env` file in the project root and add your WeatherAPI key:

   ```dotenv
   WEATHER_API_KEY=your_weatherapi_key
   ```

   Get a key from [WeatherAPI.com](https://www.weatherapi.com/). Keep `.env` private; it is ignored by Git.

5. Start the Flask development server:

   ```bash
   python app.py
   ```

6. Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

## Deploy on Render

Create a Render Web Service for this repository and configure:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn app:app`
- **Environment variable:** `WEATHER_API_KEY` set to your WeatherAPI key in the Render dashboard

Do not commit API keys or add them to the source code. The deployed service reads the key from its environment.

## Run tests

With the virtual environment active, run:

```bash
python -m unittest discover -s tests -v
```
