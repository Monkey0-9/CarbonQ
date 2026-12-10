"""Dead-reckoning trip vectorizer: GPS pings -> {km, avg velocity, idle}."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List

EARTH_RADIUS_KM = 6371.0088
IDLE_SPEED_KMH = 3.0  # below this, the device is considered idling


@dataclass
class TripVector:
    km: float
    avg_velocity_kmh: float
    idle_minutes: float
    ping_count: int

    def as_dict(self) -> Dict[str, Any]:
        return {
            "km": round(self.km, 4),
            "avg_velocity_kmh": round(self.avg_velocity_kmh, 2),
            "idle_minutes": round(self.idle_minutes, 2),
            "ping_count": self.ping_count,
        }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS-84 points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def vectorize_pings(pings: List[Dict[str, Any]]) -> TripVector:
    """
    Compress N GPS pings [{lat, lon, t}] into one trip vector.
    Raises ValueError on fewer than 2 pings or non-monotonic timestamps.
    """
    if len(pings) < 2:
        raise ValueError(f"Need at least 2 pings to form a trip vector (got {len(pings)}).")
    total_km = 0.0
    idle_minutes = 0.0
    prev = pings[0]
    for cur in pings[1:]:
        dt_s = float(cur["t"]) - float(prev["t"])
        if dt_s < 0:
            raise ValueError("Ping timestamps must be non-decreasing.")
        seg_km = haversine_km(
            float(prev["lat"]), float(prev["lon"]), float(cur["lat"]), float(cur["lon"])
        )
        total_km += seg_km
        speed_kmh = (seg_km / dt_s * 3600.0) if dt_s > 0 else 0.0
        if speed_kmh < IDLE_SPEED_KMH:
            idle_minutes += dt_s / 60.0
        prev = cur
    duration_h = (float(pings[-1]["t"]) - float(pings[0]["t"])) / 3600.0
    avg_velocity = (total_km / duration_h) if duration_h > 0 else 0.0
    return TripVector(
        km=total_km, avg_velocity_kmh=avg_velocity, idle_minutes=idle_minutes, ping_count=len(pings)
    )


def extract_telematics_regime(pings: List[Dict[str, Any]]) -> Dict[str, float]:
    """
    Extracts lightweight CPU driving-regime features from GPS pings without
    altering dead-reckoned distance.
    """
    if len(pings) < 2:
        raise ValueError(f"Need at least 2 pings to extract regime (got {len(pings)}).")

    speeds: List[float] = []
    stop_go_s = 0.0
    cruise_s = 0.0
    idle_s = 0.0
    total_s = 0.0

    prev = pings[0]
    for cur in pings[1:]:
        dt_s = float(cur["t"]) - float(prev["t"])
        if dt_s < 0:
            raise ValueError("Ping timestamps must be non-decreasing.")
        seg_km = haversine_km(
            float(prev["lat"]), float(prev["lon"]), float(cur["lat"]), float(cur["lon"])
        )
        speed_kmh = (seg_km / dt_s * 3600.0) if dt_s > 0 else 0.0
        speeds.append(speed_kmh)
        total_s += dt_s
        if speed_kmh < IDLE_SPEED_KMH:
            idle_s += dt_s
        elif speed_kmh < 15.0:
            stop_go_s += dt_s
        elif speed_kmh >= 40.0:
            cruise_s += dt_s
        prev = cur

    denom = total_s if total_s > 0.0 else 1.0
    mean_v = sum(speeds) / len(speeds)
    var_v = sum((v - mean_v) ** 2 for v in speeds) / len(speeds)
    return {
        "stop_go_ratio": round(stop_go_s / denom, 4),
        "cruise_ratio": round(cruise_s / denom, 4),
        "idle_ratio": round(idle_s / denom, 4),
        "speed_std_kmh": round(math.sqrt(var_v), 4),
    }
