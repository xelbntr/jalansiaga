"""Offline-resilient reverse geocoding helper using OpenStreetMap Nominatim."""

from collections import OrderedDict
from http.client import HTTPException
import json
from threading import Lock
from typing import Literal
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

GeocodeSource = Literal["nominatim", "fallback"]

_NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
_USER_AGENT = "JalanSiaga/0.1 (road-damage-reporting-demo)"
_CACHE_MAX_SIZE = 256

_cache: OrderedDict[tuple[float, float], str] = OrderedDict()
_cache_lock = Lock()


def clear_geocode_cache() -> None:
    """Clear the in-memory reverse geocoding cache (useful for tests)."""
    with _cache_lock:
        _cache.clear()


def _append_unique(parts: list[str], value: str) -> None:
    cleaned = value.strip()
    if not cleaned:
        return
    lower = cleaned.lower()
    if any(existing.lower() == lower for existing in parts):
        return
    parts.append(cleaned)


def format_nominatim_address(payload: dict) -> str:
    """Format a Nominatim reverse-geocode JSON payload into a concise Indonesian address."""
    addr = payload.get("address")
    parts: list[str] = []

    if isinstance(addr, dict):
        street = ""
        for key in (
            "road",
            "pedestrian",
            "footway",
            "residential",
            "path",
            "highway",
            "hamlet",
            "neighbourhood",
            "amenity",
            "building",
        ):
            raw = addr.get(key)
            if isinstance(raw, str) and raw.strip():
                street = raw.strip()
                break

        if street:
            house_number = addr.get("house_number")
            if isinstance(house_number, str) and house_number.strip():
                street = f"{street} No. {house_number.strip()}"
            _append_unique(parts, street)

        for key in ("suburb", "village", "city_district", "neighbourhood"):
            raw = addr.get(key)
            if isinstance(raw, str) and raw.strip():
                _append_unique(parts, raw)
                break

        for key in ("city", "town", "municipality", "county", "state_district"):
            raw = addr.get(key)
            if isinstance(raw, str) and raw.strip():
                _append_unique(parts, raw)
                break

        if len(parts) < 2:
            raw_state = addr.get("state")
            if isinstance(raw_state, str) and raw_state.strip():
                _append_unique(parts, raw_state)

    if parts:
        return ", ".join(parts)

    display_name = payload.get("display_name")
    if isinstance(display_name, str):
        return display_name.strip()
    return ""


def _fetch_nominatim(
    latitude: float, longitude: float, timeout_seconds: float
) -> dict:
    params = urlencode(
        {
            "format": "jsonv2",
            "lat": f"{latitude:.6f}",
            "lon": f"{longitude:.6f}",
            "accept-language": "id",
            "addressdetails": 1,
        }
    )
    req = Request(
        f"{_NOMINATIM_REVERSE_URL}?{params}",
        headers={
            "User-Agent": _USER_AGENT,
            "Accept": "application/json",
            "Accept-Language": "id",
        },
    )
    with urlopen(req, timeout=timeout_seconds) as resp:
        data = resp.read().decode("utf-8")
    parsed = json.loads(data)
    if not isinstance(parsed, dict):
        raise ValueError("Unexpected Nominatim response payload")
    return parsed


def reverse_geocode(
    latitude: float, longitude: float, timeout_seconds: float = 4.0
) -> tuple[str, GeocodeSource]:
    """Resolve latitude/longitude to a human-readable address with graceful offline fallback."""
    cache_key = (round(latitude, 5), round(longitude, 5))

    with _cache_lock:
        cached = _cache.get(cache_key)
        if cached is not None:
            _cache.move_to_end(cache_key)
            return cached, "nominatim"

    try:
        payload = _fetch_nominatim(latitude, longitude, timeout_seconds)
        formatted = format_nominatim_address(payload)
        if formatted:
            with _cache_lock:
                _cache[cache_key] = formatted
                _cache.move_to_end(cache_key)
                while len(_cache) > _CACHE_MAX_SIZE:
                    _cache.popitem(last=False)
            return formatted, "nominatim"
    except (URLError, HTTPException, TimeoutError, OSError, ValueError, KeyError):
        pass

    return f"Lokasi ({latitude:.5f}, {longitude:.5f})", "fallback"
