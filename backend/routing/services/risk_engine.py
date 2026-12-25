from enum import IntEnum
from typing import Dict, List, Any


class RiskLevel(IntEnum):
    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5

    @property
    def label(self) -> str:
        return {
            RiskLevel.LOW: "Low",
            RiskLevel.MODERATE: "Moderate",
            RiskLevel.HIGH: "High",
            RiskLevel.SEVERE: "Severe",
            RiskLevel.NO_TRAVEL: "No Travel",
        }[self]


def classify_wind(wind_mph: float, load_weight_lb: float) -> RiskLevel:
    """Apply base wind thresholds and load-weight escalation rules."""
    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL
    if 45 <= wind_mph < 55:
        return RiskLevel.NO_TRAVEL if load_weight_lb > 30000 else RiskLevel.SEVERE
    if 35 <= wind_mph < 45:
        return RiskLevel.SEVERE if load_weight_lb > 40000 else RiskLevel.HIGH
    if 25 <= wind_mph < 35:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_rain(rain_in_hr: float) -> RiskLevel:
    if rain_in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if rain_in_hr > 0.50:
        return RiskLevel.SEVERE
    if rain_in_hr > 0.25:
        return RiskLevel.HIGH
    if rain_in_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_snow(snow_in_hr: float) -> RiskLevel:
    if snow_in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if snow_in_hr > 2.0:
        return RiskLevel.SEVERE
    if snow_in_hr > 1.0:
        return RiskLevel.HIGH
    if snow_in_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def evaluate_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lb: float,
) -> Dict[str, Any]:
    """Return the highest risk level across wind (with load), rain, and snow."""
    wind_risk = classify_wind(wind_mph, load_weight_lb)
    rain_risk = classify_rain(rain_in_hr)
    snow_risk = classify_snow(snow_in_hr)

    overall = max(wind_risk, rain_risk, snow_risk)

    reasons = []
    if wind_risk == overall and overall > RiskLevel.LOW:
        reasons.append(f"Wind {wind_mph:.1f} mph")
    if rain_risk == overall and overall > RiskLevel.LOW:
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr")
    if snow_risk == overall and overall > RiskLevel.LOW:
        reasons.append(f"Snow {snow_in_hr:.2f} in/hr")

    return {
        "risk_score": int(overall),
        "risk_level": overall.label,
        "drivers": reasons or ["Clear conditions"],
    }


def summarize_route_risk(checkpoints: List[Dict[str, Any]], total_distance_miles: float) -> Dict[str, Any]:
    """
    Aggregate miles spent in each risk tier and average risk score.
    Each checkpoint represents the segment leading up to it (or equal-width interval).
    """
    if not checkpoints:
        return {
            "no_travel_miles": 0.0,
            "severe_miles": 0.0,
            "high_miles": 0.0,
            "moderate_miles": 0.0,
            "low_miles": round(total_distance_miles, 2),
            "avg_risk": 1.0,
            "max_risk_level": "Low",
            "has_no_travel": False,
        }

    miles_by_level = {level: 0.0 for level in RiskLevel}
    total_score = 0

    for i, cp in enumerate(checkpoints):
        if i == 0:
            seg_miles = cp["distance_from_start_miles"]
        else:
            seg_miles = cp["distance_from_start_miles"] - checkpoints[i - 1]["distance_from_start_miles"]

        # Ensure the first checkpoint (mile 0) doesn't distort mileage,
        # and attribute segment distance to the checkpoint's risk level.
        level = RiskLevel(cp["risk_score"])
        miles_by_level[level] += max(seg_miles, 0.0)
        total_score += cp["risk_score"]

    # Account for any trailing miles after the last checkpoint
    last_dist = checkpoints[-1]["distance_from_start_miles"]
    if total_distance_miles > last_dist:
        last_level = RiskLevel(checkpoints[-1]["risk_score"])
        miles_by_level[last_level] += (total_distance_miles - last_dist)

    max_level = RiskLevel(max(cp["risk_score"] for cp in checkpoints))

    return {
        "no_travel_miles": round(miles_by_level[RiskLevel.NO_TRAVEL], 2),
        "severe_miles": round(miles_by_level[RiskLevel.SEVERE], 2),
        "high_miles": round(miles_by_level[RiskLevel.HIGH], 2),
        "moderate_miles": round(miles_by_level[RiskLevel.MODERATE], 2),
        "low_miles": round(miles_by_level[RiskLevel.LOW], 2),
        "avg_risk": round(total_score / len(checkpoints), 2),
        "max_risk_level": max_level.label,
        "has_no_travel": miles_by_level[RiskLevel.NO_TRAVEL] > 0,
    }


def rank_routes(routes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Sort routes by:
    0. Fewest No Travel miles (safety override)
    1. Fewest Severe miles
    2. Fewest High miles
    3. Lowest average risk
    4. Shortest travel time
    """
    sorted_routes = sorted(
        routes,
        key=lambda r: (
            r["risk_summary"]["no_travel_miles"],
            r["risk_summary"]["severe_miles"],
            r["risk_summary"]["high_miles"],
            r["risk_summary"]["avg_risk"],
            r["duration_seconds"],
        ),
    )

    for idx, route in enumerate(sorted_routes):
        route["rank"] = idx + 1
        route["is_recommended"] = idx == 0

    return sorted_routes