<<<<<<< HEAD
"""Lightweight static + real-time commodity & weather proxy server for BPMA Digital Signage."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import urllib.parse

from signage_data import get_commodities_payload, get_weather_payload, write_json_response
=======
"""Lightweight static + real-time commodity proxy server for BPMA Digital Signage."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import time
import urllib.parse
import urllib.request
>>>>>>> 92d0785666b753f8bc42a6c366e324451b84ed4f

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8000"))

<<<<<<< HEAD
=======
COMMODITIES = [
    {"id": "brent", "name": "Minyak Brent", "symbol": "BZ=F", "icon": "uk", "decimals": 2, "defaultMonth": "Feb 27", "defaultPrice": 90.66},
    {"id": "wti", "name": "Minyak Mentah WTI", "symbol": "CL=F", "icon": "us", "decimals": 2, "defaultMonth": "Jan 27", "defaultPrice": 82.31},
    {"id": "gas_alam", "name": "Gas Alam", "symbol": "NG=F", "icon": "us", "decimals": 3, "defaultMonth": "Jan 27", "defaultPrice": 3.630},
    {"id": "emas", "name": "Emas", "symbol": "GC=F", "icon": "gold", "decimals": 2, "defaultMonth": "Feb 27", "defaultPrice": 3736.87},
    {"id": "perak", "name": "Perak", "symbol": "SI=F", "icon": "silver", "decimals": 3, "defaultMonth": "Mar 27", "defaultPrice": 45.408},
    {"id": "tembaga", "name": "Tembaga", "symbol": "HG=F", "icon": "us", "decimals": 4, "defaultMonth": "Mar 27", "defaultPrice": 5.5992},
]

_CACHE = {"timestamp": 0.0, "payload": None}
_CACHE_TTL_SEC = 15.0

_WEATHER_CACHE = {"timestamp": 0.0, "payload": None}
_WEATHER_CACHE_TTL_SEC = 180.0
BMKG_ADM4_CODE = "11.71.02.2007"  # Gampong Kuta Alam, Kec. Kuta Alam, Kota Banda Aceh

_MONTH_RE = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{2}\b")


def _fetch_yahoo_quote(item):
    """Fetch a single futures quote from Yahoo Finance v8 chart API."""
    symbol = urllib.parse.quote(item["symbol"], safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=2d"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        meta = data["chart"]["result"][0]["meta"]
        price = float(meta["regularMarketPrice"])
        prev_close = meta.get("chartPreviousClose") or meta.get("previousClose") or price
        prev_close = float(prev_close)
        change = price - prev_close
        change_pct = (change / prev_close * 100.0) if prev_close else 0.0
        short_name = meta.get("shortName") or ""
        m = _MONTH_RE.search(short_name)
        month = m.group(0) if m else item["defaultMonth"]
        return {
            "id": item["id"],
            "name": item["name"],
            "symbol": item["symbol"],
            "icon": item["icon"],
            "decimals": item["decimals"],
            "month": month,
            "price": price,
            "change": change,
            "changePct": change_pct,
            "live": True,
        }
    except Exception:
        return None


def get_commodities_payload():
    """Return cached or freshly fetched commodity futures quotes."""
    now = time.time()
    if _CACHE["payload"] and (now - _CACHE["timestamp"] < _CACHE_TTL_SEC):
        return _CACHE["payload"]

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_fetch_yahoo_quote, COMMODITIES))

    items = []
    live_count = 0
    for item, fetched in zip(COMMODITIES, results):
        if fetched is not None:
            items.append(fetched)
            live_count += 1
        else:
            items.append({
                "id": item["id"],
                "name": item["name"],
                "symbol": item["symbol"],
                "icon": item["icon"],
                "decimals": item["decimals"],
                "month": item["defaultMonth"],
                "price": item["defaultPrice"],
                "change": 0.0,
                "changePct": 0.0,
                "live": False,
            })

    wib = timezone(timedelta(hours=7))
    payload = {
        "updatedAt": datetime.now(wib).strftime("%H:%M:%S WIB"),
        "liveCount": live_count,
        "items": items,
    }
    if live_count > 0:
        _CACHE["timestamp"] = now
        _CACHE["payload"] = payload
    return payload


def _fetch_json(url, timeout=6):
    """Fetch and decode JSON from an external HTTP endpoint."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_bmkg_kuta_alam():
    """Fetch 3-hourly BMKG weather forecast for Kec. Kuta Alam, Banda Aceh."""
    url = f"https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4={BMKG_ADM4_CODE}"
    try:
        data = _fetch_json(url, timeout=8)
        entries = []
        for block in data.get("data", []):
            for day_slots in block.get("cuaca", []):
                if isinstance(day_slots, list):
                    entries.extend(day_slots)
        return entries or None
    except Exception:
        return None


def _fetch_open_meteo():
    """Fetch current Banda Aceh (Kuta Alam) weather from Open-Meteo as fallback."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=5.5551&longitude=95.3263"
        "&current=temperature_2m,relative_humidity_2m,is_day,precipitation,rain,showers,weather_code,cloud_cover"
        "&timezone=Asia%2FJakarta"
    )
    try:
        data = _fetch_json(url, timeout=6)
        return data.get("current") if isinstance(data, dict) else None
    except Exception:
        return None


def _is_wib_daytime():
    """Fallback daytime check for Banda Aceh in WIB (06:20 - 18:25)."""
    wib_now = datetime.now(timezone(timedelta(hours=7)))
    minutes = wib_now.hour * 60 + wib_now.minute
    return 380 <= minutes < 1105


def _classify_open_meteo(current, is_day):
    """Map Open-Meteo current observation fields to Indonesian label and icon key."""
    code = int(current.get("weather_code", 0) or 0)
    cloud = float(current.get("cloud_cover", 0) or 0)
    precip = float(current.get("precipitation", 0) or 0)
    day_suffix = "day" if is_day else "night"

    if code >= 95:
        return "Hujan Petir", "thunderstorm"
    if code in (65, 82) or (code in (61, 63, 80, 81) and precip >= 7.5):
        return "Hujan Lebat", "rain-heavy"
    if code in (63, 81) or (code in (61, 80) and precip >= 2.5):
        return "Hujan Sedang", "rain"
    if code in (61, 80):
        return "Hujan Ringan", "rain-light"
    if 51 <= code <= 57:
        return "Gerimis", "drizzle"
    if code in (45, 48):
        return "Berkabut", "fog"
    if precip >= 0.5:
        return "Hujan Ringan", "rain-light"
    if precip >= 0.15:
        return "Gerimis", "drizzle"
    if code == 3 or cloud >= 80:
        return "Berawan", "cloudy"
    if code in (1, 2) or cloud >= 25:
        return "Cerah Berawan", f"partly-cloudy-{day_suffix}"
    return "Cerah", f"clear-{day_suffix}"


def _parse_bmkg_timestamp(entry):
    """Parse BMKG forecast slot timestamp to Unix epoch seconds (UTC)."""
    raw = entry.get("datetime")
    if isinstance(raw, str) and raw:
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    utc_raw = entry.get("utc_datetime")
    if isinstance(utc_raw, str) and utc_raw:
        try:
            return datetime.strptime(utc_raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            pass
    return None


def _pick_bmkg_slot(entries, now_ts):
    """Return the BMKG forecast slot closest to the current timestamp."""
    best_entry = None
    best_diff = None
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        ts = _parse_bmkg_timestamp(entry)
        if ts is None:
            continue
        diff = abs(ts - now_ts)
        if best_diff is None or diff < best_diff:
            best_diff = diff
            best_entry = entry
    return best_entry


def _classify_bmkg(entry, is_day):
    """Map BMKG weather entry to Indonesian label and SVG icon key."""
    desc = str(entry.get("weather_desc") or "").strip()
    desc_l = desc.lower()
    try:
        code = int(entry.get("weather")) if entry.get("weather") is not None else -1
    except (TypeError, ValueError):
        code = -1
    day_suffix = "day" if is_day else "night"

    if "petir" in desc_l or "badai" in desc_l or code in (95, 96, 97, 99):
        return desc or "Hujan Petir", "thunderstorm"
    if "lebat" in desc_l or "ekstrem" in desc_l or code in (65, 82):
        return desc or "Hujan Lebat", "rain-heavy"
    if "sedang" in desc_l or code in (63, 81):
        return desc or "Hujan Sedang", "rain"
    if "gerimis" in desc_l or 51 <= code <= 57:
        return desc or "Gerimis", "drizzle"
    if "hujan" in desc_l or code in (60, 61, 80):
        return desc or "Hujan Ringan", "rain-light"
    if "kabut" in desc_l or "kabur" in desc_l or "asap" in desc_l or code in (5, 10, 45, 48):
        return desc or "Berkabut", "fog"
    if "cerah berawan" in desc_l or code in (1, 2):
        return desc or "Cerah Berawan", f"partly-cloudy-{day_suffix}"
    if "berawan" in desc_l or code in (3, 4):
        return desc or "Berawan", "cloudy"
    if "cerah" in desc_l or code == 0:
        return desc or "Cerah", f"clear-{day_suffix}"
    return desc or "Cerah Berawan", f"partly-cloudy-{day_suffix}"


def get_weather_payload():
    """Return cached or freshly fetched Banda Aceh (Kuta Alam) weather via BMKG + Open-Meteo fallback."""
    now = time.time()
    if _WEATHER_CACHE["payload"] and (now - _WEATHER_CACHE["timestamp"] < _WEATHER_CACHE_TTL_SEC):
        return _WEATHER_CACHE["payload"]

    temp = None
    label = None
    icon = None
    humidity = None
    source = None
    is_day = _is_wib_daytime()

    bmkg_entries = _fetch_bmkg_kuta_alam()
    bmkg_slot = _pick_bmkg_slot(bmkg_entries, now) if bmkg_entries else None

    if bmkg_slot and bmkg_slot.get("t") is not None:
        temp = round(float(bmkg_slot["t"]))
        label, icon = _classify_bmkg(bmkg_slot, is_day)
        if bmkg_slot.get("hu") is not None:
            humidity = int(round(float(bmkg_slot["hu"])))
        source = "BMKG (Kec. Kuta Alam)"
    else:
        om = _fetch_open_meteo()
        if om and om.get("temperature_2m") is not None:
            if "is_day" in om:
                is_day = bool(om["is_day"])
            temp = round(float(om["temperature_2m"]))
            label, icon = _classify_open_meteo(om, is_day)
            if om.get("relative_humidity_2m") is not None:
                humidity = int(round(float(om["relative_humidity_2m"])))
            source = "Open-Meteo (Fallback)"

    if temp is None or not label:
        return _WEATHER_CACHE["payload"] or {"live": False}

    wib = timezone(timedelta(hours=7))
    payload = {
        "live": True,
        "temp": temp,
        "label": label,
        "icon": icon,
        "isDay": is_day,
        "humidity": humidity,
        "source": source,
        "updatedAt": datetime.now(wib).strftime("%H:%M WIB"),
    }
    _WEATHER_CACHE["timestamp"] = now
    _WEATHER_CACHE["payload"] = payload
    return payload

>>>>>>> 92d0785666b753f8bc42a6c366e324451b84ed4f

class SignageHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

<<<<<<< HEAD
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/commodities":
            write_json_response(self, get_commodities_payload())
            return
        if parsed.path == "/api/weather":
            write_json_response(self, get_weather_payload())
=======
    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/commodities":
            self._send_json(get_commodities_payload())
            return
        if parsed.path == "/api/weather":
            self._send_json(get_weather_payload())
>>>>>>> 92d0785666b753f8bc42a6c366e324451b84ed4f
            return
        super().do_GET()


if __name__ == "__main__":
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), SignageHandler)
    print(f"BPMA Digital Signage server running at http://localhost:{PORT}")
    httpd.serve_forever()
