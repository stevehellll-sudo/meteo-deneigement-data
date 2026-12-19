#!/usr/bin/env python3
"""Dépose une copie fraîche des 4 modèles Open-Meteo pour les 7 points de
route de l'appli « Météo déneigement partage ».

Aucune adresse de client ici : seulement les 7 points de route déjà publics
dans l'appli. Écrit data.json {fetched_at, source, points:[réponses brutes]}.
"""
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROUTE_POINTS = [
    (46.84284, -71.21124),  # 00
    (46.76700, -71.33091),  # 03
    (46.81643, -71.29319),  # 04
    (46.80145, -71.30626),  # 05
    (46.92543, -71.07116),  # 06
    (46.91456, -71.30932),  # 07
    (46.77969, -71.25836),  # 13
]
MODELS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless", "gem_seamless"]
HOURLY = "temperature_2m,apparent_temperature,precipitation,snowfall,weather_code,wind_speed_10m,wind_gusts_10m"
CURRENT = "temperature_2m,apparent_temperature,weather_code,snowfall,wind_speed_10m,wind_gusts_10m,precipitation"


def toronto_hour(offset_h):
    now = datetime.now(ZoneInfo("America/Toronto")).replace(minute=0, second=0, microsecond=0)
    return now + timedelta(hours=offset_h)


def build_urls():
    lats = ",".join(str(p[0]) for p in ROUTE_POINTS)
    lons = ",".join(str(p[1]) for p in ROUTE_POINTS)
    models = ",".join(MODELS)
    start = toronto_hour(-26).strftime("%Y-%m-%dT%H:00")
    end = toronto_hour(26).strftime("%Y-%m-%dT%H:00")
    main = (
        "https://api.open-meteo.com/v1/forecast?latitude=" + lats + "&longitude=" + lons
        + "&hourly=" + HOURLY + "&current=" + CURRENT + "&daily=sunrise,sunset"
        + "&models=" + models + "&start_hour=" + start + "&end_hour=" + end
        + "&timezone=America%2FToronto"
    )
    fallback = (
        "https://historical-forecast-api.open-meteo.com/v1/forecast?latitude=" + lats
        + "&longitude=" + lons + "&hourly=" + HOURLY + "&daily=sunrise,sunset"
        + "&models=" + models
        + "&start_date=" + toronto_hour(-26).strftime("%Y-%m-%d")
        + "&end_date=" + toronto_hour(30).strftime("%Y-%m-%d")
        + "&timezone=America%2FToronto"
    )
    return main, fallback


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "meteo-deneigement-data/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def validate(points):
    if not isinstance(points, list) or len(points) != len(ROUTE_POINTS):
        return False
    for p in points:
        if not isinstance(p, dict) or not p.get("hourly") or not p["hourly"].get("time"):
            return False
        for m in MODELS:
            if "snowfall_" + m not in p["hourly"] or "temperature_2m_" + m not in p["hourly"]:
                return False
    return True


def main():
    main_url, fallback_url = build_urls()
    points, source = None, None
    for url, name in ((main_url, "direct"), (fallback_url, "secours")):
        try:
            raw = fetch(url)
            pts = raw if isinstance(raw, list) else [raw]
            if validate(pts):
                points, source = pts, name
                break
            print("réponse invalide de", name, file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print("échec", name, e, file=sys.stderr)
    if points is None:
        print("Aucune source n'a répondu valablement; data.json inchangé.", file=sys.stderr)
        return 1
    out = {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "points": points,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print("data.json écrit:", out["fetched_at"], source, len(points), "points")
    return 0


if __name__ == "__main__":
    sys.exit(main())
