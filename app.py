"""
app.py — Flask server for the North-Indian (Vedic) astrology app.

Routes
------
GET  /                 -> single-page front-end
GET  /api/geocode?q=    -> city lookup (uses the internet, Open-Meteo geocoding)
POST /api/chart         -> full birth-chart + analysis
GET  /api/health        -> liveness
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

from flask import Flask, jsonify, request, render_template

import jyotish as J
import report as R

app = Flask(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"

# Small offline fallback list (used if the internet geocoder is unreachable).
FALLBACK_CITIES = [
    {"name": "New Delhi", "country": "India", "admin1": "Delhi", "lat": 28.6139, "lon": 77.2090, "timezone": "Asia/Kolkata"},
    {"name": "Mumbai", "country": "India", "admin1": "Maharashtra", "lat": 19.0760, "lon": 72.8777, "timezone": "Asia/Kolkata"},
    {"name": "Bengaluru", "country": "India", "admin1": "Karnataka", "lat": 12.9716, "lon": 77.5946, "timezone": "Asia/Kolkata"},
    {"name": "Chennai", "country": "India", "admin1": "Tamil Nadu", "lat": 13.0827, "lon": 80.2707, "timezone": "Asia/Kolkata"},
    {"name": "Kolkata", "country": "India", "admin1": "West Bengal", "lat": 22.5726, "lon": 88.3639, "timezone": "Asia/Kolkata"},
    {"name": "Hyderabad", "country": "India", "admin1": "Telangana", "lat": 17.3850, "lon": 78.4867, "timezone": "Asia/Kolkata"},
    {"name": "Pune", "country": "India", "admin1": "Maharashtra", "lat": 18.5204, "lon": 73.8567, "timezone": "Asia/Kolkata"},
    {"name": "Ahmedabad", "country": "India", "admin1": "Gujarat", "lat": 23.0225, "lon": 72.5714, "timezone": "Asia/Kolkata"},
    {"name": "Jaipur", "country": "India", "admin1": "Rajasthan", "lat": 26.9124, "lon": 75.7873, "timezone": "Asia/Kolkata"},
    {"name": "Lucknow", "country": "India", "admin1": "Uttar Pradesh", "lat": 26.8467, "lon": 80.9462, "timezone": "Asia/Kolkata"},
    {"name": "Varanasi", "country": "India", "admin1": "Uttar Pradesh", "lat": 25.3176, "lon": 82.9739, "timezone": "Asia/Kolkata"},
    {"name": "London", "country": "United Kingdom", "admin1": "England", "lat": 51.5074, "lon": -0.1278, "timezone": "Europe/London"},
    {"name": "New York", "country": "United States", "admin1": "New York", "lat": 40.7128, "lon": -74.0060, "timezone": "America/New_York"},
    {"name": "Los Angeles", "country": "United States", "admin1": "California", "lat": 34.0522, "lon": -118.2437, "timezone": "America/Los_Angeles"},
    {"name": "Dubai", "country": "United Arab Emirates", "admin1": "Dubai", "lat": 25.2048, "lon": 55.2708, "timezone": "Asia/Dubai"},
    {"name": "Singapore", "country": "Singapore", "admin1": "", "lat": 1.3521, "lon": 103.8198, "timezone": "Asia/Singapore"},
    {"name": "Tokyo", "country": "Japan", "admin1": "Tokyo", "lat": 35.6762, "lon": 139.6503, "timezone": "Asia/Tokyo"},
    {"name": "Sydney", "country": "Australia", "admin1": "New South Wales", "lat": -33.8688, "lon": 151.2093, "timezone": "Australia/Sydney"},
    {"name": "Toronto", "country": "Canada", "admin1": "Ontario", "lat": 43.6532, "lon": -79.3832, "timezone": "America/Toronto"},
    {"name": "Kathmandu", "country": "Nepal", "admin1": "Bagmati", "lat": 27.7172, "lon": 85.3240, "timezone": "Asia/Kathmandu"},
]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    return jsonify({"ok": True, "engine": "Swiss Ephemeris (pyswisseph)",
                    "ayanamsa": "Lahiri"})


@app.route("/api/geocode")
def geocode():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify({"results": []})
    results = _geocode_online(q)
    source = "open-meteo"
    if not results:
        source = "offline"
        ql = q.lower()
        results = [c for c in FALLBACK_CITIES
                   if ql in c["name"].lower() or ql in (c["admin1"] or "").lower()
                   or ql in c["country"].lower()][:8]
    return jsonify({"results": results, "source": source})


def _geocode_online(q):
    params = urllib.parse.urlencode({"name": q, "count": 8, "language": "en",
                                     "format": "json"})
    url = f"{GEOCODE_URL}?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "JyotishApp/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []
    out = []
    for r in data.get("results", []):
        out.append({
            "name": r.get("name"),
            "country": r.get("country", ""),
            "admin1": r.get("admin1", ""),
            "lat": r.get("latitude"),
            "lon": r.get("longitude"),
            "timezone": r.get("timezone", "UTC"),
            "population": r.get("population"),
        })
    return out


@app.route("/api/tz")
def tz_lookup():
    """Resolve an IANA timezone for raw coordinates (offline)."""
    try:
        lat = float(request.args.get("lat"))
        lon = float(request.args.get("lon"))
    except (TypeError, ValueError):
        return jsonify({"error": "lat/lon required"}), 400
    try:
        from timezonefinder import TimezoneFinder
        tzf = TimezoneFinder()
        name = tzf.timezone_at(lat=lat, lng=lon) or "UTC"
    except Exception:
        name = "UTC"
    return jsonify({"timezone": name})


@app.route("/api/chart", methods=["POST"])
def chart():
    body = request.get_json(force=True, silent=True) or {}
    try:
        date = body["date"]                      # YYYY-MM-DD
        time_s = body.get("time", "12:00")       # HH:MM[:SS]
        y, m, d = (int(x) for x in date.split("-"))
        parts = [int(x) for x in time_s.split(":")]
        while len(parts) < 3:
            parts.append(0)
        hh, mm, ss = parts[:3]
        lat = float(body["lat"])
        lon = float(body["lon"])
        tzname = body.get("tz") or "UTC"
        place = body.get("place", "")
        name = body.get("name", "")
        gender = body.get("gender", "")
        ayanamsa = body.get("ayanamsa", "lahiri")
        unknown_time = bool(body.get("unknownTime"))
    except (KeyError, ValueError, TypeError) as e:
        return jsonify({"error": f"Missing or invalid field: {e}"}), 400

    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return jsonify({"error": "Coordinates out of range"}), 400

    try:
        chart_data = J.compute_chart(y, m, d, hh, mm, ss, lat, lon, tzname,
                                     place_name=place, name=name, gender=gender,
                                     ayanamsa=ayanamsa)
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": f"Calculation failed: {e}"}), 500

    chart_data["meta"]["unknown_time"] = unknown_time
    analysis = R.build_report(chart_data)
    return jsonify({"chart": chart_data, "report": analysis})


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", "8090"))
    app.run(host="0.0.0.0", port=port, debug=False)
