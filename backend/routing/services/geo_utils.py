import math
from datetime import datetime, timedelta
from typing import List, Tuple, Dict, Any

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def sample_route_checkpoints(
    coords: List[Tuple[float, float]],
    total_distance_miles: float,
    total_duration_seconds: float,
    departure_time: datetime,
    interval_miles: int = 25,
) -> List[Dict[str, Any]]:
    """
    Interpolate checkpoints along `coords` [(lat, lon), ...] every `interval_miles`.
    Always includes origin (mile 0) and destination (final mile).
    """
    if not coords:
        return []

    interval_miles = max(1, interval_miles)
    checkpoints = []

    def make_cp(lat: float, lon: float, dist_miles: float) -> Dict[str, Any]:
        fraction = (dist_miles / total_distance_miles) if total_distance_miles > 0 else 0.0
        eta = departure_time + timedelta(seconds=total_duration_seconds * min(fraction, 1.0))
        return {
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "distance_from_start_miles": round(dist_miles, 2),
            "eta_iso": eta.isoformat(),
            "eta_dt": eta,
        }

    # Start checkpoint
    checkpoints.append(make_cp(coords[0][0], coords[0][1], 0.0))

    accumulated = 0.0
    next_target = float(interval_miles)

    for i in range(1, len(coords)):
        lat1, lon1 = coords[i - 1]
        lat2, lon2 = coords[i]
        seg_dist = haversine_miles(lat1, lon1, lat2, lon2)

        if seg_dist == 0:
            continue

        while accumulated + seg_dist >= next_target:
            overshoot = next_target - accumulated
            ratio = overshoot / seg_dist
            interp_lat = lat1 + (lat2 - lat1) * ratio
            interp_lon = lon1 + (lon2 - lon1) * ratio

            checkpoints.append(make_cp(interp_lat, interp_lon, next_target))
            next_target += interval_miles

        accumulated += seg_dist

    # Always include destination if not already very close to last checkpoint
    if total_distance_miles - checkpoints[-1]["distance_from_start_miles"] > 1.0:
        checkpoints.append(make_cp(coords[-1][0], coords[-1][1], total_distance_miles))

    return checkpoints