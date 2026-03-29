"""
tools/weather_tool.py
---------------------
Fetches current weather conditions for any city using the public wttr.in API.

No API key is required — wttr.in is a free, open weather service.
"""

from __future__ import annotations

from typing import Any, Dict

import requests

from base_tool import BaseTool

_WTTR_URL     = "https://wttr.in/{city}?format=j1"
_TIMEOUT_SECS = 10

# Mapping from wttr.in numeric weather codes to human-readable descriptions
_CONDITION_MAP: Dict[str, str] = {
    "113": "Clear / Sunny",
    "116": "Partly Cloudy",
    "119": "Cloudy",
    "122": "Overcast",
    "143": "Mist",
    "176": "Patchy Rain",
    "179": "Patchy Snow",
    "182": "Patchy Sleet",
    "185": "Patchy Freezing Drizzle",
    "200": "Thundery Outbreaks",
    "227": "Blowing Snow",
    "230": "Blizzard",
    "248": "Fog",
    "260": "Freezing Fog",
    "263": "Light Drizzle",
    "266": "Light Drizzle",
    "281": "Freezing Drizzle",
    "284": "Heavy Freezing Drizzle",
    "293": "Light Rain",
    "296": "Light Rain",
    "299": "Moderate Rain",
    "302": "Moderate Rain",
    "305": "Heavy Rain",
    "308": "Heavy Rain",
    "311": "Light Sleet",
    "314": "Moderate/Heavy Sleet",
    "317": "Light Sleet",
    "320": "Moderate/Heavy Snow Showers",
    "323": "Light Snow",
    "326": "Light Snow",
    "329": "Moderate Snow",
    "332": "Moderate Snow",
    "335": "Heavy Snow",
    "338": "Heavy Snow",
    "350": "Ice Pellets",
    "353": "Light Rain Shower",
    "356": "Moderate/Heavy Rain Shower",
    "359": "Torrential Rain Shower",
    "362": "Light Sleet Shower",
    "365": "Moderate/Heavy Sleet Shower",
    "368": "Light Snow Shower",
    "371": "Moderate/Heavy Snow Shower",
    "374": "Light Ice Pellet Shower",
    "377": "Moderate/Heavy Ice Pellet Shower",
    "386": "Patchy Light Rain with Thunder",
    "389": "Moderate/Heavy Rain with Thunder",
    "392": "Patchy Light Snow with Thunder",
    "395": "Moderate/Heavy Snow with Thunder",
}


class WeatherTool(BaseTool):
    """
    Retrieves current weather data (temperature, humidity, wind, conditions)
    for a specified city using the public wttr.in JSON API.
    """

    @property
    def name(self) -> str:
        return "get_weather"

    @property
    def description(self) -> str:
        return (
            "Gets the current weather conditions for a city, including temperature "
            "(Celsius and Fahrenheit), humidity, wind speed, UV index, and a "
            "general weather description."
        )

    def execute(self, city: str) -> str:
        """
        Args:
            city: Name of the city (and optionally country), e.g. 'London' or
                  'New York, US'.

        Returns:
            A formatted weather report string.
        """
        city_encoded = city.replace(" ", "+")
        url = _WTTR_URL.format(city=city_encoded)

        try:
            response = requests.get(url, timeout=_TIMEOUT_SECS)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.ConnectionError:
            return "Error: Could not connect to the weather service. Check your internet connection."
        except requests.exceptions.Timeout:
            return "Error: Weather service timed out. Try again shortly."
        except requests.exceptions.HTTPError as exc:
            return f"Error: Weather service returned HTTP {exc.response.status_code}."
        except ValueError:
            return "Error: Could not parse weather data. The city name may be unrecognised."

        try:
            current = data["current_condition"][0]
            area    = data["nearest_area"][0]

            city_name = area["areaName"][0]["value"]
            country   = area["country"][0]["value"]

            temp_c    = current["temp_C"]
            temp_f    = current["temp_F"]
            feels_c   = current["FeelsLikeC"]
            humidity  = current["humidity"]
            wind_kmph = current["windspeedKmph"]
            wind_dir  = current["winddir16Point"]
            uv_index  = current.get("uvIndex", "N/A")
            vis_km    = current.get("visibility", "N/A")
            weather_code = current.get("weatherCode", "")
            condition = _CONDITION_MAP.get(str(weather_code), current.get("weatherDesc", [{}])[0].get("value", "Unknown"))

            return (
                f"Weather in {city_name}, {country}:\n"
                f"  Condition:   {condition}\n"
                f"  Temperature: {temp_c}°C  ({temp_f}°F)\n"
                f"  Feels like:  {feels_c}°C\n"
                f"  Humidity:    {humidity}%\n"
                f"  Wind:        {wind_kmph} km/h {wind_dir}\n"
                f"  UV Index:    {uv_index}\n"
                f"  Visibility:  {vis_km} km"
            )
        except (KeyError, IndexError) as exc:
            return f"Error: Unexpected data format from weather service ({exc})."

    def get_declaration(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": (
                            "The city to get weather for, e.g. 'Tokyo', "
                            "'Paris', or 'São Paulo, Brazil'."
                        ),
                    }
                },
                "required": ["city"],
            },
        }
