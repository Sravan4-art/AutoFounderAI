import json
import os
import urllib.request


def _fetch_json(url: str, timeout: int = 4) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AutoFounderAI/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_current_location(override_location: str = "") -> str:
    if override_location and override_location.strip():
        return override_location.strip()

    env_loc = os.getenv("DEFAULT_LOCATION", "").strip()
    if env_loc:
        return env_loc

    # Primary IP lookup
    try:
        data = _fetch_json("https://ipapi.co/json/", timeout=4)
        parts = [data.get("city"), data.get("region"), data.get("country_name")]
        loc = ", ".join(p for p in parts if p)
        if loc:
            return loc
    except Exception:
        pass

    # Secondary IP lookup fallback
    try:
        data = _fetch_json("https://ipwho.is/", timeout=4)
        if data.get("success", True):
            parts = [data.get("city"), data.get("region"), data.get("country")]
            loc = ", ".join(p for p in parts if p)
            if loc:
                return loc
    except Exception:
        pass

    return "India"