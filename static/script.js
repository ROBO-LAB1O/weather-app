"use strict";

const form = document.getElementById("weather-search-form");
const cityInput = document.getElementById("city");
const submitButton = document.getElementById("weather-submit-button");
const submitLabel = document.getElementById("weather-submit-label");
const errorBanner = document.getElementById("weather-error");
const recentSection = document.getElementById("recent-searches");
const recentList = document.getElementById("recent-search-list");
const temperatureValue = document.querySelector(".metric-card .metric-value");
const recentStorageKey = "atmos.recent-searches";
const maxRecentSearches = 5;
let temperatureUnit = "C";
let currentTemperatureCelsius = temperatureValue.dataset.temperatureCelsius
    ? Number(temperatureValue.dataset.temperatureCelsius)
    : null;
let isSearching = false;

function showError(message) {
    errorBanner.textContent = message;
    errorBanner.hidden = false;
}

function clearError() {
    errorBanner.textContent = "";
    errorBanner.hidden = true;
}

function formatTemperature(celsius) {
    const rawValue = temperatureUnit === "C" ? celsius : (celsius * 9) / 5 + 32;
    const roundedValue = Math.round((rawValue + Number.EPSILON) * 10) / 10;
    const formattedValue = Number.isInteger(roundedValue)
        ? String(roundedValue)
        : roundedValue.toFixed(1);
    return `${formattedValue}°${temperatureUnit}`;
}

function renderTemperature() {
    if (Number.isFinite(currentTemperatureCelsius)) {
        temperatureValue.textContent = formatTemperature(currentTemperatureCelsius);
    }
}

function setTemperatureUnit(unit) {
    temperatureUnit = unit;
    document.querySelectorAll(".unit-toggle button").forEach((button) => {
        button.setAttribute("aria-pressed", String(button.dataset.unit === unit));
    });
    renderTemperature();
}

function readRecentSearches() {
    let storedSearches;
    try {
        storedSearches = window.localStorage.getItem(recentStorageKey);
    } catch {
        showError("This browser does not allow access to recent-search storage.");
        return null;
    }

    if (storedSearches === null) {
        return [];
    }

    try {
        const searches = JSON.parse(storedSearches);
        if (!Array.isArray(searches)) {
            throw new TypeError("Recent searches must be a list.");
        }
        return searches
            .filter((city) => typeof city === "string" && city.trim())
            .slice(0, maxRecentSearches);
    } catch {
        try {
            window.localStorage.removeItem(recentStorageKey);
        } catch {
            showError("Saved searches could not be cleared from this browser.");
            return null;
        }
        showError("Saved searches were invalid and have been cleared.");
        return [];
    }
}

function renderRecentSearches(searches) {
    recentList.replaceChildren();
    recentSection.hidden = searches.length === 0;

    searches.forEach((city) => {
        const item = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = city;
        button.setAttribute("aria-label", `Search weather for ${city}`);
        button.addEventListener("click", () => {
            cityInput.value = city;
            form.requestSubmit();
        });
        item.append(button);
        recentList.append(item);
    });
}

function saveRecentSearch(city) {
    const searches = readRecentSearches();
    if (searches === null) {
        return false;
    }

    const updatedSearches = [
        city,
        ...searches.filter((recentCity) => recentCity.toLowerCase() !== city.toLowerCase()),
    ].slice(0, maxRecentSearches);

    try {
        window.localStorage.setItem(recentStorageKey, JSON.stringify(updatedSearches));
    } catch {
        showError("Weather loaded, but this browser could not save recent searches.");
        return false;
    }

    renderRecentSearches(updatedSearches);
    return true;
}

function isWeatherPayload(data) {
    return Boolean(
        data &&
        typeof data.city === "string" &&
        typeof data.data_label === "string" &&
        typeof data.preview_note === "string" &&
        Array.isArray(data.metrics) &&
        data.metrics.length === 4 &&
        data.metrics.every((metric) =>
            metric &&
            typeof metric.label === "string" &&
            typeof metric.value === "string" &&
            typeof metric.detail === "string" &&
            typeof metric.icon === "string"
        ) &&
        typeof data.metrics[0].temperature_celsius === "number" &&
        Number.isFinite(data.metrics[0].temperature_celsius) &&
        data.place_info &&
        typeof data.place_info.country === "string" &&
        typeof data.place_info.local_time === "string" &&
        typeof data.place_info.local_time_iso === "string" &&
        typeof data.place_info.timezone === "string" &&
        typeof data.place_info.is_day === "boolean" &&
        typeof data.place_info.day_period === "string"
    );
}

function updateWeather(data) {
    document.getElementById("location-title").textContent = data.city;
    document.getElementById("data-label").textContent = data.data_label;
    document.getElementById("preview-note").textContent = data.preview_note;

    const info = data.place_info;
    const region = typeof info.region === "string" ? info.region.trim() : "";
    document.getElementById("location-country").textContent =
        region ? `${region} · ${info.country}` : info.country;
    const localTime = document.getElementById("local-time");
    localTime.textContent = info.local_time;
    localTime.dateTime = info.local_time_iso;
    document.getElementById("timezone-label").textContent =
        `local time · ${info.timezone}`;

    const dayNightBadge = document.getElementById("day-night-badge");
    dayNightBadge.classList.toggle("is-day", info.is_day);
    dayNightBadge.classList.toggle("is-night", !info.is_day);
    document.getElementById("day-night-icon").textContent =
        info.is_day ? "☀" : "☾";
    document.getElementById("day-night-label").textContent = info.day_period;
    document.getElementById("location-meta").hidden = false;
    document.getElementById("location-prompt").hidden = true;

    const cards = document.querySelectorAll(".metric-card");
    data.metrics.forEach((metric, index) => {
        const card = cards[index];
        card.querySelector(".metric-icon").textContent = metric.icon;
        card.querySelector(".metric-label").textContent = metric.label;
        const value = card.querySelector(".metric-value");
        if (index === 0) {
            currentTemperatureCelsius = metric.temperature_celsius;
            value.dataset.temperatureCelsius = String(currentTemperatureCelsius);
            value.textContent = formatTemperature(currentTemperatureCelsius);
        } else {
            value.textContent = metric.value;
        }
        card.querySelector(".metric-detail").textContent = metric.detail;
    });
}

document.querySelectorAll(".unit-toggle button").forEach((button) => {
    button.addEventListener("click", () => setTemperatureUnit(button.dataset.unit));
});

const recentSearches = readRecentSearches();
if (recentSearches !== null) {
    renderRecentSearches(recentSearches);
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (isSearching) {
        return;
    }

    clearError();

    const city = cityInput.value.trim();
    if (!city) {
        showError("Enter a city name.");
        cityInput.focus();
        return;
    }

    isSearching = true;
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 15000);
    submitButton.disabled = true;
    form.setAttribute("aria-busy", "true");
    form.classList.add("is-loading");
    submitLabel.textContent = "Loading...";

    try {
        let response;
        try {
            response = await fetch(form.dataset.apiUrl, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ city }),
                signal: controller.signal,
            });
        } catch (error) {
            showError(
                error.name === "AbortError"
                    ? "The weather request timed out. Please try again."
                    : "Could not reach the weather service. Check your connection and try again."
            );
            return;
        }

        let data;
        try {
            data = await response.json();
        } catch {
            showError("The server returned an invalid response. Please try again.");
            return;
        }

        if (!response.ok) {
            showError(
                data && typeof data.error === "string"
                    ? data.error
                    : "Weather lookup failed. Please try another city."
            );
            return;
        }

        if (!isWeatherPayload(data)) {
            showError("The server returned incomplete weather data. Please try again.");
            return;
        }

        updateWeather(data);
        saveRecentSearch(data.city);
    } finally {
        window.clearTimeout(timeoutId);
        isSearching = false;
        submitButton.disabled = false;
        form.classList.remove("is-loading");
        submitLabel.textContent = "Get Weather";
        form.removeAttribute("aria-busy");
    }
});
