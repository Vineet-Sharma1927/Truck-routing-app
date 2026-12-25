import math
import polyline
import requests
from typing import List, Tuple, Dict, Any

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
HEADERS = {"User-Agent": "SpotterTruckRoutingApp/1.0 (assignment-demo)"}


def geocode_place(query: str) -> Dict[str, Any]:
    """Convert an address/city string into (lat, lon, display_name) via Nominatim."""
    resp = requests.get(
        NOMINATIM_URL,
        params={"q": query, "format": "json", "limit": 1},
        headers=HEADERS,
        timeout=10,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        raise ValueError(f"Could not geocode location: '{query}'")

    top = results[0]
    return {
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),
        "name": top.get("display_name", query),
    }


def _fetch_osrm(coords_lon_lat: List[Tuple[float, float]], alternatives: int = 3) -> List[Dict[str, Any]]:
    coord_str = ";".join(f"{lon},{lat}" for lon, lat in coords_lon_lat)
    resp = requests.get(
        f"{OSRM_URL}/{coord_str}",
        params={
            "alternatives": str(alternatives) if len(coords_lon_lat) == 2 else "false",
            "overview": "full",
            "geometries": "polyline",
        },
        headers=HEADERS,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != "Ok":
        return []
    return data.get("routes", [])


def _perpendicular_waypoint(
    origin: Tuple[float, float],
    dest: Tuple[float, float],
    offset_ratio: float,
) -> Tuple[float, float]:
    """Compute a (lon, lat) waypoint offset perpendicular to the origin-dest midpoint."""
    lat1, lon1 = origin
    lat2, lon2 = dest
    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    # Perpendicular vector (-dlon, dlat) scaled by offset_ratio
    wp_lat = mid_lat + (-dlon * offset_ratio)
    wp_lon = mid_lon + (dlat * offset_ratio)
    return (wp_lon, wp_lat)


def get_three_routes(origin: Dict[str, Any], dest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Fetch 3 route options from OSRM.
    If OSRM returns fewer than 3 alternatives, generate deterministic detours
    via perpendicular midpoints so the 3-route requirement is always met.
    """
    o_lon_lat = (origin["lon"], origin["lat"])
    d_lon_lat = (dest["lon"], dest["lat"])

    raw_routes = _fetch_osrm([o_lon_lat, d_lon_lat], alternatives=3)

    # Deduplicate by rounded distance + duration
    seen = set()
    unique_routes = []

    def add_if_unique(r: Dict[str, Any]):
        sig = (round(r["distance"], -2), round(r["duration"], -1))
        if sig not in seen:
            seen.add(sig)
            unique_routes.append(r)

    for r in raw_routes:
        add_if_unique(r)

    # Fallback offsets if OSRM returned < 3 routes
    for ratio in (0.15, -0.15, 0.25, -0.25):
        if len(unique_routes) >= 3:
            break
        wp = _perpendicular_waypoint((origin["lat"], origin["lon"]), (dest["lat"], dest["lon"]), ratio)
        try:
            detour_routes = _fetch_osrm([o_lon_lat, wp, d_lon_lat], alternatives=1)
            for r in detour_routes:
                add_if_unique(r)
        except requests.RequestException:
            continue

    if not unique_routes:
        raise RuntimeError("No drivable routes found between origin and destination.")

    formatted = []
    for idx, r in enumerate(unique_routes[:3]):
        decoded_coords = polyline.decode(r["geometry"])  # [(lat, lon), ...]
        distance_miles = r["distance"] * 0.000621371
        formatted.append({
            "id": f"route_{idx + 1}",
            "name": f"Route {idx + 1}",
            "distance_miles": round(distance_miles, 2),
            "duration_seconds": round(r["duration"]),
            "coords": decoded_coords,  # [(lat, lon), ...]
        })

    return formatted