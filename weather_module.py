# weather_module.py
import os
import requests


API_KEY = "9497a9eb73a1e07b6fc065ca95a4bcbd"
VILLE = "N'Djamena,TD"


def obtenir_meteo_actuelle():
    if not API_KEY:
        return {
            "ville": "N'Djamena",
            "temperature": 32,
            "humidite": 40,
            "description": "donnees meteo par defaut",
            "vent": 5,
            "condition": "Clear"
        }

    try:
        url = "https://api.openweathermap.org/data/2.5/weather"

        params = {
            "q": VILLE,
            "appid": API_KEY,
            "units": "metric",
            "lang": "fr"
        }

        reponse = requests.get(url, params=params, timeout=8)
        data = reponse.json()

        if reponse.status_code != 200:
            raise Exception("Erreur API meteo")

        return {
            "ville": data.get("name", "N'Djamena"),
            "temperature": data["main"]["temp"],
            "humidite": data["main"]["humidity"],
            "description": data["weather"][0]["description"],
            "vent": data["wind"]["speed"],
            "condition": data["weather"][0]["main"]
        }

    except Exception:
        return {
            "ville": "N'Djamena",
            "temperature": 32,
            "humidite": 40,
            "description": "donnees meteo par defaut",
            "vent": 5,
            "condition": "Clear"
        }


def obtenir_previsions_5jours():
    if not API_KEY:
        return []

    try:
        url = "https://api.openweathermap.org/data/2.5/forecast"

        params = {
            "q": VILLE,
            "appid": API_KEY,
            "units": "metric",
            "lang": "fr"
        }

        reponse = requests.get(url, params=params, timeout=8)
        data = reponse.json()

        if reponse.status_code != 200:
            return []

        previsions = []

        for item in data["list"][::8]:
            previsions.append({
                "date": item["dt_txt"].split(" ")[0],
                "temperature": item["main"]["temp"],
                "condition": item["weather"][0]["description"]
            })

        return previsions

    except Exception:
        return []


def coefficient_meteo(condition):
    coefficients = {
        "Clear": 1.10,
        "Clouds": 1.00,
        "Rain": 0.75,
        "Thunderstorm": 0.60,
        "Drizzle": 0.85,
        "Mist": 0.90,
        "Dust": 0.80
    }

    return coefficients.get(condition, 1.0)