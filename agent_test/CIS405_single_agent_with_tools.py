# ============================================================
# Single Agent + Multiple Tools using Microsoft Agent Framework
# Backend: Ollama (local)
#
# Install:
#   pip install "agent-framework[ollama]" httpx
#
# Pull a tool-capable model:
#   ollama pull qwen3:4b
# ============================================================

import asyncio
import math
import datetime
import httpx
from agent_framework.ollama import OllamaChatClient
from agent_framework import Agent
from timezonefinder import TimezoneFinder
import geocoder
import reverse_geocode as rg
import random

# ── Tool 1: Current Time ─────────────────────────────────────

def get_current_time(timezone: str = "UTC") -> str:
    """Return the current date and time in UTC."""
    now = datetime.datetime.utcnow()
    return f"Current UTC time: {now.strftime('%Y-%m-%d %H:%M:%S')} (requested tz label: {timezone})"


# ── Tool 2: Calculator ───────────────────────────────────────

def calculate(expression: str) -> str:
    """
    Safely evaluate a mathematical expression and return the result.
    Supports: +, -, *, /, **, sqrt, pi, e, abs, round, pow
    Examples: '2 ** 10', 'sqrt(144)', '3.14 * 5 ** 2'
    """
    allowed = {
        "sqrt": math.sqrt,
        "pi":   math.pi,
        "e":    math.e,
        "abs":  abs,
        "round": round,
        "pow":  pow,
    }
    try:
        result = eval(expression, {"__builtins__": {}}, allowed)
        return f"Result of `{expression}` = {result}"
    except Exception as exc:
        return f"Error evaluating expression: {exc}"


# ── Tool 3: Weather ──────────────────────────────────────────

def get_weather(city: str) -> str:
    """
    Fetch current weather for a city using the Open-Meteo API (no API key needed).
    Returns temperature in °C and wind speed in km/h.
    """
    try:
        # Step 1: geocode city → lat/lon
        geo = httpx.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=8,
        )
        geo.raise_for_status()
        results = geo.json().get("results")
        if not results:
            return f"Could not find city: {city}"

        lat  = results[0]["latitude"]
        lon  = results[0]["longitude"]
        name = results[0]["name"]

        # Step 2: fetch weather at those coordinates
        wx = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "current_weather": True},
            timeout=8,
        )
        wx.raise_for_status()
        cw = wx.json()["current_weather"]

        return (
            f"Weather in {name}: {cw['temperature']}°C, "
            f"wind {cw['windspeed']} km/h, "
            f"weather code {cw['weathercode']}"
        )
    except Exception as exc:
        return f"Weather lookup failed: {exc}"


# ── Tool 4: Wikipedia Summary ────────────────────────────────

def search_wikipedia(query: str) -> str:
    """
    Return a short plain-text summary from Wikipedia for the given search query.
    Example query: 'Python programming language'
    """
    try:
        slug = query.strip().replace(" ", "_")
        resp = httpx.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}",
            timeout=8,
        )
        if resp.status_code == 200:
            return resp.json().get("extract", "No summary available.")
        return f"Wikipedia returned status {resp.status_code} for '{query}'."
    except Exception as exc:
        return f"Wikipedia lookup failed: {exc}"


# ── Tool 5: Unit Converter ───────────────────────────────────

def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """
    Convert a value between common units.
    Supported conversions:
      Temperature : celsius ↔ fahrenheit ↔ kelvin
      Length      : km ↔ miles, meters ↔ feet
      Weight      : kg ↔ pounds
    """
    key = (from_unit.lower(), to_unit.lower())
    conversions = {
        ("celsius",    "fahrenheit"): lambda v: v * 9/5 + 32,
        ("fahrenheit", "celsius"):    lambda v: (v - 32) * 5/9,
        ("celsius",    "kelvin"):     lambda v: v + 273.15,
        ("kelvin",     "celsius"):    lambda v: v - 273.15,
        ("fahrenheit", "kelvin"):     lambda v: (v - 32) * 5/9 + 273.15,
        ("kelvin",     "fahrenheit"): lambda v: (v - 273.15) * 9/5 + 32,
        ("km",         "miles"):      lambda v: v * 0.621371,
        ("miles",      "km"):         lambda v: v * 1.60934,
        ("meters",     "feet"):       lambda v: v * 3.28084,
        ("feet",       "meters"):     lambda v: v * 0.3048,
        ("kg",         "pounds"):     lambda v: v * 2.20462,
        ("pounds",     "kg"):         lambda v: v * 0.453592,
    }
    fn = conversions.get(key)
    if fn:
        result = fn(value)
        return f"{value} {from_unit} = {result:.4f} {to_unit}"
    return f"Unsupported conversion: {from_unit} → {to_unit}"

# ── Tool 6:  get time based on location───────────────────────────────────

def get_timezone(city: str) -> str:
    
    geo = httpx.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=8,
        )
    geo.raise_for_status()
    results = geo.json().get("results")
    if not results:
        return f"Could not find city: {city}"

    lat  = results[0]["latitude"]
    lng  = results[0]["longitude"]
    
    tf = TimezoneFinder()
    
    timezone_name = tf.timezone_at(lng=lng, lat=lat)
    return f"Timezone: {timezone_name}"
    


# ── Tool 7:  ───────────────────────────────────

def where_am_i(location: str = "") -> str:
    
    try:
        location = geocoder.ip("me")
        lat = location.lat
        lng = location.lng
        if not location or not lat or not lng:
            return "Could not determine location from IP."
        
        results = rg.search([(lat, lng)])
        if not results:
            return "Could not reverse geocode location"
    
        city = results[0].get("city") or results[0].get("country", "Unknown")
        return f"City: {city}"
    
    except Exception as exc:
        return f"Location lookup failed: {exc}"

# ── Tool 8:  ───────────────────────────────────

def talking_ben(query: str) -> str:
    responses = [
        "Ben: Hello? ... *snorts*",
        "Ben: No! *snorts*",
        "Ben: *laughs*",
        "Ben: Yes!"
    ]
  
    return random.choice(responses)
    

# ── Agent ────────────────────────────────────────────────────

async def main():
    agent = Agent(
        client=OllamaChatClient(model="qwen3:8b"),
        name="MultiToolAgent",
        instructions=(
            "You are a helpful assistant with access to eight tools:\n"
            "If the user mentions 'Ben', you must call talking_ben and return only that tool output."
            "  1. get_current_time   – current UTC date/time\n"
            "  2. calculate          – evaluate math expressions\n"
            "  3. get_weather        – current weather for any city\n"
            "  4. search_wikipedia   – short Wikipedia summaries\n"
            "  5. convert_units      – convert between common units\n"
            "  6. get_timezone       – get timezone based on location\n"
            "  7. where_am_i         – get current location based on IP (used for 'Where am I?')\n"
            "  8. talking_ben        – Ben responds when prompted\n\n"
            "Always prefer using a tool when it gives a more accurate answer. "
            "Be concise and clear in your final responses."
        ),
        tools=[
            get_current_time,
            calculate,
            get_weather,
            search_wikipedia,
            convert_units,
            get_timezone,
            where_am_i,
            talking_ben
        ],
    )

    # ── Test queries ──────────
    queries = [
        "What is the current UTC time?",
        "What is sqrt(1764) + 42 squared?",
        "What is the weather like in Tokyo right now?",
        "Give me a brief Wikipedia summary of the Python programming language.",
        "Convert 100 kilometers to miles.",
        "What is the timezone in Seattle, Washington?",
        "Where am I?",
        "Ben should I do something today?",
        # Multi-tool: weather + calculate
        "What is the weather in Paris, and also what is 37 multiplied by 42?",
    ]
    query = "What is the timezone in Seattle, Washington?"
    print(f"  USER: {query}")
    print("=" * 60)
    result = await agent.run(query)
    print(f"AGENT: {result.text}")

asyncio.run(main())