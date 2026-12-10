"""
CarbonQ Live, Government, Institutional & Open-Source Data Ingestion Engine.

Aggregates real-world datasets and live APIs into CarbonQ's training schema:
1. Open-Meteo (Open-Source Weather Archive & Live Forecast) -> real daily temp_ambient, cdd, temp_dev
2. UK National Grid / NESO Carbon Intensity API (Gov/System Operator) -> live & historical grid gCO2/kWh & fuel mix
3. World Bank Open Data API (Institutional) -> India electricity & CO2 per-capita baselines
4. Our World in Data / Ember Energy Data (Open-Source Institutional) -> India/UK/US grid carbon & renewables share
5. UK DESNZ 2023 Empirical Household Benchmark (Gov CSV in data/external/) -> real observed_co2e_kg rows
6. Live CarbonQ Database (activities table) -> real user-logged activity telemetry when present

All network calls are fail-safe with local JSON/CSV caching under data/external/live_cache/
so offline or CI environments degrade cleanly without breaking training.
"""

from __future__ import annotations

import csv
import json
import math
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np
import pandas as pd

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE_CACHE_DIR = os.path.join(_REPO_ROOT, "data", "external", "live_cache")

# Major urban centers across India, China, and global benchmarks for Open-Meteo real weather
WEATHER_CITIES: List[Dict[str, Any]] = [
    {"name": "Delhi", "country": "IND", "lat": 28.6139, "lon": 77.2090},
    {"name": "Mumbai", "country": "IND", "lat": 19.0760, "lon": 72.8777},
    {"name": "Bengaluru", "country": "IND", "lat": 12.9716, "lon": 77.5946},
    {"name": "Chennai", "country": "IND", "lat": 13.0827, "lon": 80.2707},
    {"name": "Kolkata", "country": "IND", "lat": 22.5726, "lon": 88.3639},
    {"name": "Hyderabad", "country": "IND", "lat": 17.3850, "lon": 78.4867},
    {"name": "Beijing", "country": "CHN", "lat": 39.9042, "lon": 116.4074},
    {"name": "Shanghai", "country": "CHN", "lat": 31.2304, "lon": 121.4737},
    {"name": "Shenzhen", "country": "CHN", "lat": 22.5431, "lon": 114.0579},
    {"name": "Guangzhou", "country": "CHN", "lat": 23.1291, "lon": 113.2644},
    {"name": "Chengdu", "country": "CHN", "lat": 30.5728, "lon": 104.0668},
    {"name": "London", "country": "GBR", "lat": 51.5072, "lon": -0.1276},
    {"name": "NewYork", "country": "USA", "lat": 40.7128, "lon": -74.0060},
]

DEFAULT_TIMEOUT_S = 12.0


def _ensure_cache_dir() -> str:
    os.makedirs(LIVE_CACHE_DIR, exist_ok=True)
    return LIVE_CACHE_DIR


def _read_cache(filename: str) -> Optional[Any]:
    path = os.path.join(LIVE_CACHE_DIR, filename)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def _write_cache(filename: str, payload: Any) -> str:
    _ensure_cache_dir()
    path = os.path.join(LIVE_CACHE_DIR, filename)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    return path


# ---------------------------------------------------------------------------
# 1. Open-Meteo (Open-Source Historical + Live Weather)
# ---------------------------------------------------------------------------


_LIVE_TEMP_CACHE: Dict[str, Tuple[float, float]] = {}

_REGION_COORDS: Dict[str, Tuple[float, float]] = {
    "IN-NAT": (28.6139, 77.2090),
    "IN-KA": (12.9716, 77.5946),
    "IND": (28.6139, 77.2090),
    "CN": (39.9042, 116.4074),
    "CN-NAT": (39.9042, 116.4074),
    "CHN": (39.9042, 116.4074),
    "US": (40.7128, -74.0060),
    "US-NAT": (40.7128, -74.0060),
    "USA": (40.7128, -74.0060),
    "GB": (51.5072, -0.1276),
    "UK": (51.5072, -0.1276),
    "GBR": (51.5072, -0.1276),
    "EU": (52.5200, 13.4050),
    "DE": (52.5200, 13.4050),
    "JP": (35.6762, 139.6503),
    "AU": (-33.8688, 151.2093),
    "BR": (-23.5505, -46.6333),
}


def fetch_live_temperature_for_region(
    region: str = "IN-NAT", timeout_s: float = 1.5
) -> Optional[float]:
    """Fetch current 2m ambient temperature (°C) from Open-Meteo with 15-min TTL cache."""
    import time

    key = region.upper()
    now = time.time()
    cached = _LIVE_TEMP_CACHE.get(key)
    if cached is not None and (now - cached[1]) < 900:
        return cached[0]

    lat, lon = _REGION_COORDS.get(key, _REGION_COORDS["IN-NAT"])
    try:
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}&current=temperature_2m"
        )
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.get(url)
            resp.raise_for_status()
            temp = (resp.json().get("current") or {}).get("temperature_2m")
            if temp is not None:
                val = float(temp)
                _LIVE_TEMP_CACHE[key] = (val, now)
                return val
    except Exception:
        return None
    return None


def fetch_open_meteo_weather(
    days: int = 365, timeout_s: float = DEFAULT_TIMEOUT_S
) -> Tuple[Dict[str, List[Dict[str, Any]]], str]:
    """Fetch real daily mean temperatures for India, China, UK, and US cities via Open-Meteo."""
    cache_file = "open_meteo_global_weather.json"
    end_dt = date.today() - timedelta(days=2)
    start_dt = end_dt - timedelta(days=max(30, days) - 1)
    city_series: Dict[str, List[Dict[str, Any]]] = {}

    try:
        with httpx.Client(timeout=timeout_s) as client:
            for city in WEATHER_CITIES:
                url = (
                    "https://archive-api.open-meteo.com/v1/archive"
                    f"?latitude={city['lat']}&longitude={city['lon']}"
                    f"&start_date={start_dt.isoformat()}&end_date={end_dt.isoformat()}"
                    "&daily=temperature_2m_mean&timezone=auto"
                )
                resp = client.get(url)
                resp.raise_for_status()
                data = resp.json().get("daily", {})
                dates = data.get("time", [])
                temps = data.get("temperature_2m_mean", [])
                records = [
                    {"date": d, "temp_c": float(t)}
                    for d, t in zip(dates, temps)
                    if t is not None
                ]
                if records:
                    city_series[city["name"]] = records
        if city_series:
            _write_cache(
                cache_file,
                {
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "source": "Open-Meteo Historical Weather API",
                    "cities": city_series,
                },
            )
            return city_series, "live"
    except Exception:
        pass

    cached = _read_cache(cache_file)
    if cached and cached.get("cities"):
        return cached["cities"], "cached"
    return {}, "fallback"


# ---------------------------------------------------------------------------
# 2. UK National Grid / NESO Carbon Intensity API (Gov / System Operator)
# ---------------------------------------------------------------------------


def fetch_uk_grid_carbon_intensity(
    days: int = 30,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> Tuple[Dict[str, Any], str]:
    """Fetch live + historical UK National Grid (NESO) carbon intensity & generation mix."""
    cache_file = "uk_neso_grid_intensity.json"
    try:
        with httpx.Client(timeout=timeout_s) as client:
            now_resp = client.get("https://api.carbonintensity.org.uk/intensity")
            now_resp.raise_for_status()
            gen_resp = client.get("https://api.carbonintensity.org.uk/generation")
            gen_resp.raise_for_status()

            # Fetch historical carbon intensity in 14-day chunks (API limit per request)
            daily_means: Dict[str, List[float]] = {}
            series_kg: List[float] = []
            end_dt = datetime.now(timezone.utc)
            remaining = max(2, min(days, 90))
            cursor_end = end_dt
            while remaining > 0:
                chunk_days = min(14, remaining)
                cursor_start = cursor_end - timedelta(days=chunk_days)
                url = (
                    "https://api.carbonintensity.org.uk/intensity/"
                    f"{cursor_start.strftime('%Y-%m-%dT%H:%MZ')}/"
                    f"{cursor_end.strftime('%Y-%m-%dT%H:%MZ')}"
                )
                hist_resp = client.get(url)
                if hist_resp.status_code == 200:
                    for item in hist_resp.json().get("data", []):
                        val = (item.get("intensity") or {}).get("actual") or (
                            item.get("intensity") or {}
                        ).get("forecast")
                        ts = item.get("from", "")[:10]
                        if val is not None:
                            kg_val = float(val) / 1000.0
                            series_kg.append(kg_val)
                            if ts:
                                daily_means.setdefault(ts, []).append(kg_val)
                cursor_end = cursor_start
                remaining -= chunk_days

            daily_history = [
                {"date": d, "kg_per_kwh": round(float(np.mean(vals)), 4)}
                for d, vals in sorted(daily_means.items())
            ]

            now_data = (now_resp.json().get("data") or [{}])[0]
            intensity_obj = now_data.get("intensity") or {}
            current_gco2 = intensity_obj.get("actual") or intensity_obj.get("forecast") or 180
            gen_mix = (gen_resp.json().get("data") or {}).get("generationmix", [])

            payload = {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "source": "UK National Grid ESO / NESO Carbon Intensity API",
                "current_kg_per_kwh": round(float(current_gco2) / 1000.0, 4),
                "series_kg_per_kwh": series_kg or [round(float(current_gco2) / 1000.0, 4)],
                "daily_history": daily_history,
                "generation_mix": gen_mix,
            }
            _write_cache(cache_file, payload)
            return payload, "live"
    except Exception:
        pass

    cached = _read_cache(cache_file)
    if cached:
        return cached, "cached"
    return {
        "source": "UK NESO fallback",
        "current_kg_per_kwh": 0.207,
        "series_kg_per_kwh": [0.207],
        "daily_history": [],
        "generation_mix": [],
    }, "fallback"


# ---------------------------------------------------------------------------
# 3. World Bank Open Data API (Institutional)
# ---------------------------------------------------------------------------


def fetch_world_bank_india_priors(
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> Tuple[Dict[str, Any], str]:
    """Fetch India, China, US, and UK electricity & CO2 per-capita baselines from World Bank API."""
    cache_file = "world_bank_global_priors.json"
    indicators = {
        "elec_kwh_per_capita": "EG.USE.ELEC.KH.PC",
        "co2_tonnes_per_capita": "EN.ATM.CO2E.PC",
    }
    results: Dict[str, Dict[str, Any]] = {}
    try:
        with httpx.Client(timeout=timeout_s) as client:
            for key, ind in indicators.items():
                url = (
                    f"https://api.worldbank.org/v2/country/IND;CHN;USA;GBR/indicator/{ind}"
                    "?format=json&per_page=80"
                )
                resp = client.get(url)
                resp.raise_for_status()
                body = resp.json()
                if isinstance(body, list) and len(body) > 1 and body[1]:
                    for row in body[1]:
                        if row.get("value") is None:
                            continue
                        iso3 = row.get("countryiso3code") or (row.get("country") or {}).get("id")
                        if not iso3:
                            continue
                        country_bucket = results.setdefault(iso3, {})
                        if key not in country_bucket:
                            country_bucket[key] = {
                                "year": row.get("date"),
                                "value": float(row["value"]),
                            }
        if results:
            payload = {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "source": "World Bank Open Data API (IND, CHN, USA, GBR)",
                "countries": results,
                "indicators": results.get("IND", {}),
            }
            _write_cache(cache_file, payload)
            return payload, "live"
    except Exception:
        pass

    cached = _read_cache(cache_file)
    if cached:
        return cached, "cached"
    return {
        "source": "World Bank fallback",
        "countries": {
            "IND": {"elec_kwh_per_capita": {"year": "2024", "value": 1222.8}},
            "CHN": {"elec_kwh_per_capita": {"year": "2024", "value": 6400.0}},
        },
        "indicators": {"elec_kwh_per_capita": {"year": "2024", "value": 1222.8}},
    }, "fallback"


# ---------------------------------------------------------------------------
# 4. Our World in Data (OWID) / Ember Open-Source Energy Dataset
# ---------------------------------------------------------------------------


def fetch_owid_energy_priors(
    timeout_s: float = 25.0,
) -> Tuple[Dict[str, Any], str]:
    """Stream OWID energy CSV and extract historical (2015+) IND/CHN/GBR/USA/WLD grid metrics."""
    cache_file = "owid_energy_priors.json"
    url = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
    target_isos = {"IND", "CHN", "GBR", "USA", "OWID_WRL"}
    keep_cols = [
        "iso_code",
        "country",
        "year",
        "carbon_intensity_elec",
        "fossil_share_elec",
        "renewables_share_elec",
        "per_capita_electricity",
    ]
    extracted: Dict[str, Dict[str, Any]] = {}
    history: Dict[str, List[Dict[str, Any]]] = {}
    try:
        with httpx.Client(timeout=timeout_s, follow_redirects=True) as client:
            with client.stream("GET", url) as resp:
                resp.raise_for_status()
                lines_iter = (line for line in resp.iter_lines())
                reader = csv.DictReader(lines_iter)
                for row in reader:
                    iso = row.get("iso_code", "")
                    if iso not in target_isos:
                        continue
                    try:
                        yr = int(row.get("year") or 0)
                    except ValueError:
                        continue
                    if yr < 2015:
                        continue
                    ci = row.get("carbon_intensity_elec")
                    if not ci:
                        continue
                    parsed = {
                        c: (
                            float(row[c])
                            if c not in ("iso_code", "country", "year") and row.get(c)
                            else row.get(c)
                        )
                        for c in keep_cols
                    }
                    history.setdefault(iso, []).append(parsed)
                    prev = extracted.get(iso)
                    if prev is None or yr >= int(prev["year"]):
                        extracted[iso] = parsed
        if extracted:
            payload = {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "source": "Our World in Data / Ember Energy Dataset (IND, CHN, GBR, USA, WRL)",
                "countries": extracted,
                "history": history,
            }
            _write_cache(cache_file, payload)
            return payload, "live"
    except Exception:
        pass

    cached = _read_cache(cache_file)
    if cached:
        return cached, "cached"
    return {
        "source": "OWID fallback",
        "countries": {
            "IND": {"year": "2023", "carbon_intensity_elec": 716.0, "renewables_share_elec": 22.0},
            "CHN": {"year": "2023", "carbon_intensity_elec": 582.0, "renewables_share_elec": 31.0},
        },
        "history": {},
    }, "fallback"


# ---------------------------------------------------------------------------
# 5. Local Empirical Benchmarks & Live CarbonQ DB Activities
# ---------------------------------------------------------------------------


def load_uk_desnz_as_training_rows() -> pd.DataFrame:
    """Convert UK DESNZ 2023 empirical household observations into CarbonQ training schema."""
    from carbonq.core.metrology_engine import calculate_baseline
    from carbonq.data_engine.external_loader import load_uk_desnz_benchmark

    try:
        raw = load_uk_desnz_benchmark()
    except FileNotFoundError:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for idx, row in raw.iterrows():
        elec = float(row.get("electricity_kwh", 0.0))
        car = float(row.get("car_km", 0.0))
        transit = float(row.get("transit_km", 0.0))
        e_true = float(row.get("observed_co2e_kg", 0.0))
        if e_true <= 0:
            continue

        activities = []
        if elec > 0:
            activities.append(
                {"category": "electricity", "activity_type": "grid_power_net", "raw_quantity": elec, "raw_unit": "kWh"}
            )
        if car > 0:
            activities.append(
                {"category": "transport", "activity_type": "car_petrol_compact", "raw_quantity": car, "raw_unit": "km"}
            )
        if transit > 0:
            activities.append(
                {"category": "transport", "activity_type": "metro_rail", "raw_quantity": transit, "raw_unit": "km"}
            )
        if not activities:
            continue

        e_base = float(calculate_baseline(activities)["baseline_co2e"])
        max_phys = 0.35 * e_base
        r_true = float(np.clip(e_true - e_base, -max_phys, max_phys))
        stratum = 2 if car > transit else 1

        rows.append(
            {
                "persona_id": f"uk_desnz_{idx:04d}",
                "stratum": stratum,
                "day": 1,
                "dow": idx % 7,
                "dow_sin": round(math.sin(2 * math.pi * (idx % 7) / 7.0), 4),
                "dow_cos": round(math.cos(2 * math.pi * (idx % 7) / 7.0), 4),
                "temp_ambient": 14.5,
                "cdd": 0.0,
                "temp_dev": 7.5,
                "congestion_index": 1.15,
                "occupancy": 1,
                "km_car": round(car, 2),
                "km_metro": round(transit, 2),
                "km_2w": 0.0,
                "kwh_elec": round(elec, 2),
                "food_co2e": 1.85,
                "waste_kg": 0.7,
                "goods_items": 0,
                "e_base": round(e_base, 4),
                "r_true": round(r_true, 4),
                "e_true": round(e_true, 4),
                "ef_grid_marginal": 0.207,
                "data_source": "uk_desnz_2023",
            }
        )
    return pd.DataFrame(rows)


def load_live_db_activities() -> pd.DataFrame:
    """Pull real user activity logs from CarbonQ's database if available."""
    try:
        from carbonq.db.models import Activity
        from carbonq.db.session import SessionLocal
    except Exception:
        return pd.DataFrame()

    try:
        with SessionLocal() as db:
            records = (
                db.query(Activity)
                .filter(Activity.is_deleted.is_(False))
                .order_by(Activity.activity_date.asc())
                .all()
            )
    except Exception:
        return pd.DataFrame()

    if not records:
        return pd.DataFrame()

    grouped: Dict[Tuple[str, date], Dict[str, float]] = {}
    for rec in records:
        key = (str(rec.user_id), rec.activity_date)
        bucket = grouped.setdefault(
            key,
            {
                "km_car": 0.0,
                "km_metro": 0.0,
                "km_2w": 0.0,
                "kwh_elec": 0.0,
                "food_co2e": 0.0,
                "waste_kg": 0.0,
                "goods_items": 0.0,
                "e_base": 0.0,
            },
        )
        qty = float(rec.normalized_quantity or 0.0)
        atype = (rec.activity_type or "").lower()
        cat = (rec.category or "").lower()
        if "car" in atype:
            bucket["km_car"] += qty
        elif "metro" in atype or "rail" in atype:
            bucket["km_metro"] += qty
        elif "2w" in atype or "scooter" in atype or "motorcycle" in atype:
            bucket["km_2w"] += qty
        elif cat == "electricity":
            bucket["kwh_elec"] += qty
        elif cat == "food":
            bucket["food_co2e"] += float(rec.co2e_kg or 0.0)
        elif cat == "waste":
            bucket["waste_kg"] += qty
        elif cat == "goods":
            bucket["goods_items"] += qty
        bucket["e_base"] += float(rec.co2e_kg or 0.0)

    rows: List[Dict[str, Any]] = []
    min_date = min(k[1] for k in grouped)
    for (uid, dt), b in grouped.items():
        day_num = (dt - min_date).days + 1
        dow = dt.weekday()
        stratum = 2 if b["km_car"] > max(b["km_metro"], b["km_2w"]) else (3 if b["km_2w"] > b["km_metro"] else 1)
        rows.append(
            {
                "persona_id": f"db_{uid[:8]}",
                "stratum": stratum,
                "day": day_num,
                "dow": dow,
                "dow_sin": round(math.sin(2 * math.pi * dow / 7.0), 4),
                "dow_cos": round(math.cos(2 * math.pi * dow / 7.0), 4),
                "temp_ambient": 27.5,
                "cdd": 3.5,
                "temp_dev": 5.5,
                "congestion_index": 1.25,
                "occupancy": 1,
                "km_car": round(b["km_car"], 2),
                "km_metro": round(b["km_metro"], 2),
                "km_2w": round(b["km_2w"], 2),
                "kwh_elec": round(b["kwh_elec"], 2),
                "food_co2e": round(b["food_co2e"], 3),
                "waste_kg": round(b["waste_kg"], 2),
                "goods_items": int(b["goods_items"]),
                "e_base": round(b["e_base"], 4),
                "r_true": 0.0,
                "e_true": round(b["e_base"], 4),
                "ef_grid_marginal": 0.716,
                "data_source": "carbonq_live_db",
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 6. Unified Live-Enriched Training Dataset Builder
# ---------------------------------------------------------------------------


def build_live_enriched_dataset(
    num_personas: int = 250,
    num_days: int = 180,
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Build a training dataset grounded in live & institutional sources:
    - Real Open-Meteo daily temperatures across 6 Indian metro cities
    - Real UK NESO live/historical grid carbon intensity variance
    - World Bank & OWID India institutional grid/electricity priors
    - UK DESNZ 2023 empirical household observations
    - Live CarbonQ DB user activity records (if any)
    """
    from carbonq.data_engine.synthetic_generator import generate_longitudinal_dataset

    weather_cities, weather_status = fetch_open_meteo_weather(days=num_days)
    uk_grid, uk_grid_status = fetch_uk_grid_carbon_intensity(days=min(num_days, 60))
    wb_priors, wb_status = fetch_world_bank_india_priors()
    owid_priors, owid_status = fetch_owid_energy_priors()

    # Determine country grid emission factors from OWID/Ember if available
    owid_countries = owid_priors.get("countries") or {}
    country_ef: Dict[str, float] = {}
    for iso, default_ef in [("IND", 0.716), ("CHN", 0.582), ("GBR", 0.207), ("USA", 0.369)]:
        ci_g = (owid_countries.get(iso) or {}).get("carbon_intensity_elec")
        country_ef[iso] = round(float(ci_g) / 1000.0, 4) if ci_g else default_ef
    ef_elec_live = country_ef["IND"]

    # Generate base longitudinal population, then ground weather & grid covariates in live data
    df = generate_longitudinal_dataset(num_personas=num_personas, num_days=num_days, seed=seed)
    df["data_source"] = "live_calibrated_population"

    city_country_map = {c["name"]: c["country"] for c in WEATHER_CITIES}

    # Attach historical + live grid carbon intensity variation scaled to each city's country baseline
    uk_daily = uk_grid.get("daily_history") or []
    if uk_daily:
        uk_vals = np.array([float(r["kg_per_kwh"]) for r in uk_daily], dtype=float)
        uk_mean = float(np.mean(uk_vals)) if np.mean(uk_vals) > 0 else 0.207
        rel_curve = uk_vals / uk_mean
    else:
        rel_curve = np.array([1.0], dtype=float)

    if weather_cities:
        city_names = sorted(weather_cities.keys())
        rng = np.random.RandomState(seed)
        persona_city = {
            pid: city_names[i % len(city_names)]
            for i, pid in enumerate(df["persona_id"].unique())
        }
        # Map (city, day_idx) -> (temp_c, dow)
        temp_lookup: Dict[Tuple[str, int], Tuple[float, int]] = {}
        for cname, recs in weather_cities.items():
            tail = recs[-num_days:]
            for d_idx, rec in enumerate(tail, start=1):
                try:
                    dt = date.fromisoformat(rec["date"])
                    dow = dt.weekday()
                except Exception:
                    dow = d_idx % 7
                temp_lookup[(cname, d_idx)] = (float(rec["temp_c"]), dow)

        new_temps = []
        new_cdds = []
        new_tdevs = []
        new_dows = []
        new_dsin = []
        new_dcos = []
        new_efs = []
        for pid, d, old_t, old_dow in zip(
            df["persona_id"], df["day"], df["temp_ambient"], df["dow"]
        ):
            cname = persona_city[pid]
            c_iso = city_country_map.get(cname, "IND")
            base_ef = country_ef.get(c_iso, ef_elec_live)
            new_efs.append(round(base_ef * float(rel_curve[(int(d) - 1) % len(rel_curve)]), 4))
            t_val, dow_val = temp_lookup.get((cname, int(d)), (float(old_t), int(old_dow)))
            t_val = float(t_val + rng.normal(0, 0.3))
            new_temps.append(round(t_val, 2))
            new_cdds.append(round(max(0.0, t_val - 24.0), 2))
            new_tdevs.append(round(abs(t_val - 22.0), 2))
            new_dows.append(dow_val)
            new_dsin.append(round(math.sin(2 * math.pi * dow_val / 7.0), 4))
            new_dcos.append(round(math.cos(2 * math.pi * dow_val / 7.0), 4))

        df["temp_ambient"] = new_temps
        df["cdd"] = new_cdds
        df["temp_dev"] = new_tdevs
        df["dow"] = new_dows
        df["dow_sin"] = new_dsin
        df["dow_cos"] = new_dcos
        df["ef_grid_marginal"] = new_efs
    else:
        day_indices = (df["day"].astype(int).values - 1) % len(rel_curve)
        df["ef_grid_marginal"] = np.round(ef_elec_live * rel_curve[day_indices], 4)

    # Incorporate empirical UK DESNZ 2023 rows + live CarbonQ DB rows
    desnz_df = load_uk_desnz_as_training_rows()
    db_df = load_live_db_activities()

    frames = [df]
    if not desnz_df.empty:
        frames.append(desnz_df)
    if not db_df.empty:
        frames.append(db_df)

    combined = pd.concat(frames, ignore_index=True)

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_rows": int(len(combined)),
        "sources": {
            "open_meteo_weather": {
                "status": weather_status,
                "cities": list(weather_cities.keys()),
            },
            "uk_neso_grid_intensity": {
                "status": uk_grid_status,
                "current_kg_per_kwh": uk_grid.get("current_kg_per_kwh"),
                "historical_days": len(uk_grid.get("daily_history") or []),
            },
            "world_bank_global": {
                "status": wb_status,
                "countries": list((wb_priors.get("countries") or {}).keys()),
            },
            "owid_ember_energy": {
                "status": owid_status,
                "country_ef_kg_per_kwh": country_ef,
            },
            "uk_desnz_2023": {"rows": int(len(desnz_df))},
            "carbonq_live_db": {"rows": int(len(db_df))},
        },
    }
    _write_cache("provenance_manifest.json", manifest)
    return combined, manifest
