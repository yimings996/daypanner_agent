import httpx
import math
from typing import Optional
from backend.config import OSRM_BASE_URL

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
SPEED = {"walking": 5, "driving": 50, "transit": 30}  #km/h, used as fallback


async def geocode(place: str) -> Optional[tuple[float, float]]:
    async with httpx.AsyncClient(timeout=10.0, headers={"User-Agent": "ai-planner-agent/1.0"}) as client:
        try:
            resp = await client.get(NOMINATIM_URL, params={"q": place, "format": "json", "limit": 1})
            resp.raise_for_status()
            results = resp.json()
            if results:
                return float(results[0]["lat"]), float(results[0]["lon"])
        except httpx.HTTPError:
            pass
    return None


async def estimate_travel_time(origin: str, destination: str, mode: str = "driving") -> dict:
    origin_coords = await geocode(origin)
    dest_coords = await geocode(destination)

    if not origin_coords or not dest_coords:
        return {"error": f"Could not geocode one or both locations: '{origin}', '{destination}'"}

    #try osrm first since it uses real road data
    if mode in ("walking", "driving"):
        profile = "foot" if mode == "walking" else "driving"
        url = (
            f"{OSRM_BASE_URL}/{profile}/"
            f"{origin_coords[1]},{origin_coords[0]};"
            f"{dest_coords[1]},{dest_coords[0]}"
        )
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp = await client.get(url, params={"overview": "false"})
                resp.raise_for_status()
                data = resp.json()
                if data.get("code") == "Ok":
                    duration_seconds = data["routes"][0]["duration"]
                    distance_meters = data["routes"][0]["distance"]
                    return {
                        "origin": origin,
                        "destination": destination,
                        "mode": mode,
                        "duration_minutes": round(duration_seconds / 60),
                        "distance_km": round(distance_meters / 1000, 2),
                    }
            except httpx.HTTPError:
                pass

    #haversine fallback when osrm fails or mode is transit
    lat1, lon1 = origin_coords
    lat2, lon2 = dest_coords
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    dist_km = R * 2 * math.asin(math.sqrt(a))
    speed = SPEED.get(mode, 30)
    duration_min = round((dist_km / speed) * 60)

    return {
        "origin": origin,
        "destination": destination,
        "mode": mode,
        "duration_minutes": duration_min,
        "distance_km": round(dist_km, 2),
        "note": "Estimated via straight-line distance (heuristic)",
    }
