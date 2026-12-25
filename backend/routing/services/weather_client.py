import requests
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple
from .risk_engine import evaluate_checkpoint_risk

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _batch_open_meteo(
    points: List[Tuple[float, float]],
    forecast_days: int = 3,
) -> List[Dict[str, Any]]:
    """
    Fetch hourly wind (mph), rain (in/hr), and snow (in/hr) for multiple (lat, lon)
    points in a single HTTP request.
    """
    if not points:
        return []

    lats = ",".join(f"{p[0]:.4f}" for p in points)
    lons = ",".join(f"{p[1]:.4f}" for p in points)

    resp = requests.get(
        OPEN_METEO_URL,
        params={
            "latitude": lats,
            "longitude": lons,
            "hourly": "wind_speed_10m,rain,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "UTC",
            "forecast_days": forecast_days,
        },
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()

    # Open-Meteo returns a single dict if 1 point was requested, or a list if >1
    return data if isinstance(data, list) else [data]


def _extract_hour_weather(location_data: Dict[str, Any], target_dt: datetime) -> Tuple[float, float, float]:
    """Find the closest hourly forecast entry to target_dt (UTC)."""
    hourly = location_data.get("hourly", {})
    units = location_data.get("hourly_units", {})
    times = hourly.get("time", [])
    winds = hourly.get("wind_speed_10m", [])
    rains = hourly.get("rain", [])
    snows = hourly.get("snowfall", [])

    if not times:
        return (0.0, 0.0, 0.0)

    target_utc = target_dt.astimezone(timezone.utc) if target_dt.tzinfo else target_dt.replace(tzinfo=timezone.utc)
    target_str = target_utc.strftime("%Y-%m-%dT%H:00")

    try:
        idx = times.index(target_str)
    except ValueError:
        # Clamp to nearest available forecast hour
        idx = 0 if target_str < times[0] else len(times) - 1

    wind = float(winds[idx] or 0.0)
    rain = float(rains[idx] or 0.0)
    snow = float(snows[idx] or 0.0)

    # Guard against Open-Meteo returning snowfall in cm
    if units.get("snowfall") == "cm":
        snow = snow / 2.54

    return (wind, rain, snow)


def enrich_checkpoints_with_weather(
    routes: List[Dict[str, Any]],
    load_weight_lb: float,
) -> None:
    """
    Batch-fetch weather for every checkpoint across all routes in ONE API call
    and attach weather + risk evaluation in-place.
    """
    all_points = []
    refs = []  # (route_idx, cp_idx)

    for r_idx, route in enumerate(routes):
        for cp_idx, cp in enumerate(route["checkpoints"]):
            all_points.append((cp["lat"], cp["lon"]))
            refs.append((r_idx, cp_idx))

    if not all_points:
        return

    # Open-Meteo handles ~100+ coordinates per call; chunk by 80 to stay safe
    weather_results = []
    chunk_size = 80
    for i in range(0, len(all_points), chunk_size):
        weather_results.extend(_batch_open_meteo(all_points[i : i + chunk_size], forecast_days=4))

    for (r_idx, cp_idx), loc_data in zip(refs, weather_results):
        cp = routes[r_idx]["checkpoints"][cp_idx]
        wind, rain, snow = _extract_hour_weather(loc_data, cp["eta_dt"])
        risk = evaluate_checkpoint_risk(wind, rain, snow, load_weight_lb)

        cp["weather"] = {
            "wind_mph": round(wind, 1),
            "rain_in_hr": round(rain, 2),
            "snow_in_hr": round(snow, 2),
        }
        cp.update(risk)
        del cp["eta_dt"]  # Remove non-JSON-serializable datetime object


def build_corridor_heatmap(
    routes: List[Dict[str, Any]],
    departure_dt: datetime,
    load_weight_lb: float,
) -> Dict[str, Any]:
    """
    Generate an aspect-ratio-matched (~48-point) grid covering the bounding box
    of all routes, fetch 48 hours of hourly weather in 1 API call, and return
    compact per-hour risk scores for 60fps slider scrubbing on the frontend.
    """
    all_lats = [lat for r in routes for lat, _ in r["coords"]]
    all_lons = [lon for r in routes for _, lon in r["coords"]]

    min_lat, max_lat = min(all_lats), max(all_lats)
    min_lon, max_lon = min(all_lons), max(all_lons)

    # Add 10% padding around the corridor
    lat_pad = max((max_lat - min_lat) * 0.1, 0.15)
    lon_pad = max((max_lon - min_lon) * 0.1, 0.15)
    min_lat -= lat_pad
    max_lat += lat_pad
    min_lon -= lon_pad
    max_lon += lon_pad

    lat_span = max_lat - min_lat
    lon_span = max_lon - min_lon
    aspect = lon_span / max(lat_span, 0.1)

    # Keep ~48 points total, distributed proportionally to corridor shape
    cols = max(4, min(10, round((48 * aspect) ** 0.5)))
    rows = max(4, min(10, round(48 / cols)))

    grid_points = []
    for i in range(rows):
        lat = min_lat + lat_span * (i / max(rows - 1, 1))
        for j in range(cols):
            lon = min_lon + lon_span * (j / max(cols - 1, 1))
            grid_points.append((round(lat, 4), round(lon, 4)))

    weather_results = _batch_open_meteo(grid_points, forecast_days=3)

    dep_utc = departure_dt.astimezone(timezone.utc) if departure_dt.tzinfo else departure_dt.replace(tzinfo=timezone.utc)
    dep_str = dep_utc.strftime("%Y-%m-%dT%H:00")

    # Determine starting index for hour 0
    first_times = weather_results[0].get("hourly", {}).get("time", []) if weather_results else []
    try:
        start_idx = first_times.index(dep_str)
    except ValueError:
        start_idx = 0

    hours_count = 49  # 0 to 48 inclusive
    timestamps = first_times[start_idx : start_idx + hours_count]

    points_payload = []
    for (lat, lon), loc_data in zip(grid_points, weather_results):
        hourly = loc_data.get("hourly", {})
        units = loc_data.get("hourly_units", {})
        winds = hourly.get("wind_speed_10m", [])
        rains = hourly.get("rain", [])
        snows = hourly.get("snowfall", [])
        snow_is_cm = units.get("snowfall") == "cm"

        scores = []
        for h in range(len(timestamps)):
            idx = start_idx + h
            w = float(winds[idx] or 0.0) if idx < len(winds) else 0.0
            r = float(rains[idx] or 0.0) if idx < len(rains) else 0.0
            s = float(snows[idx] or 0.0) if idx < len(snows) else 0.0
            if snow_is_cm:
                s /= 2.54

            risk = evaluate_checkpoint_risk(w, r, s, load_weight_lb)
            scores.append(risk["risk_score"])

        points_payload.append({
            "lat": lat,
            "lon": lon,
            "scores": scores,  # Array of length 49 (values 1..5)
        })

    return {
        "timestamps": timestamps,
        "points": points_payload,
    }