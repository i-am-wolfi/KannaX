# Copyright (C) 2020 by UsergeTeam@Github, < https://github.com/UsergeTeam >.
#
# Editado por fnixdev — sem chave de API (Open-Meteo).

from datetime import datetime

import aiohttp

from kannax import Config, Message, kannax

CHANNEL = kannax.getCLogger(__name__)

_WEATHER_CODES = {
    0: "Céu limpo",
    1: "Predominantemente limpo",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Neblina",
    48: "Neblina com geada",
    51: "Garoa leve",
    53: "Garoa",
    55: "Garoa intensa",
    56: "Garoa congelante leve",
    57: "Garoa congelante intensa",
    61: "Chuva leve",
    63: "Chuva",
    65: "Chuva forte",
    66: "Chuva congelante leve",
    67: "Chuva congelante forte",
    71: "Neve leve",
    73: "Neve",
    75: "Neve forte",
    77: "Grãos de neve",
    80: "Pancadas de chuva leves",
    81: "Pancadas de chuva",
    82: "Pancadas de chuva fortes",
    85: "Pancadas de neve leves",
    86: "Pancadas de neve fortes",
    95: "Tempestade",
    96: "Tempestade com granizo leve",
    99: "Tempestade com granizo forte",
}


def _direction(deg: int) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[int((deg + 22.5) % 360 // 45)]


def _hour(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%H:%M")


@kannax.on_cmd(
    "weather",
    about={
        "header": "use this to get weather details",
        "description": "get weather info for any city (no API key needed)",
        "examples": ["{tr}weather (default city)", "{tr}weather colombo (city name)"],
    },
)
async def weather_get(message: Message):
    """weather info from Open-Meteo, sem chave de API."""
    city = (message.input_str or Config.WEATHER_DEFCITY or "").strip()
    if not city:
        await message.edit("`Informe uma cidade ou defina WEATHER_DEFCITY.`", del_in=5)
        return
    await message.edit(f"`Buscando o clima de {city}...`")
    try:
        async with aiohttp.ClientSession() as ses:
            async with ses.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={
                    "name": city.split(",")[0].strip(),
                    "count": 1,
                    "language": "pt",
                    "format": "json",
                },
                timeout=aiohttp.ClientTimeout(total=15),
            ) as res:
                places = (await res.json()).get("results") or []
            if not places:
                await message.edit(f"`Cidade não encontrada: {city}.`", del_in=5)
                return
            place = places[0]
            async with ses.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": (
                        "temperature_2m,relative_humidity_2m,apparent_temperature,"
                        "weather_code,wind_speed_10m,wind_direction_10m"
                    ),
                    "daily": "sunrise,sunset",
                    "timezone": "auto",
                    "forecast_days": 1,
                },
                timeout=aiohttp.ClientTimeout(total=15),
            ) as res:
                data = await res.json()
    except Exception as err:
        await message.err(text=err, del_in=5)
        return

    cur = data["current"]
    daily = data["daily"]
    temp = cur["temperature_2m"]
    feels = cur["apparent_temperature"]
    wind = cur["wind_speed_10m"]
    desc = _WEATHER_CODES.get(
        cur["weather_code"], f"Código {cur['weather_code']}"
    )
    await message.edit(
        f"**Clima — {place['name']}, {place['country']}**\n"
        f"🌡️ `{temp:.0f}°C | {temp * 9 / 5 + 32:.0f}°F` "
        f"(sensação `{feels:.0f}°C`)\n"
        f"💧 Umidade: `{cur['relative_humidity_2m']}%`\n"
        f"💨 Vento: `{wind:.0f} km/h | {wind / 1.609344:.0f} mph, "
        f"{_direction(cur['wind_direction_10m'])}`\n"
        f"🌅 Nascer: `{_hour(daily['sunrise'][0])}` · "
        f"🌇 Pôr: `{_hour(daily['sunset'][0])}`\n"
        f"☁️ **{desc}**\n"
        f"`{_hour(cur['time'])} · {place['timezone']}`"
    )
    await CHANNEL.log(f"check `{city}` weather results")
