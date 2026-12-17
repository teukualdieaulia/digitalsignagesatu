"""Shared real-time commodity and weather data fetchers for BPMA Digital Signage."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import base64
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import uuid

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


def _fetch_yahoo_quote(item):
    """Fetch a single futures quote from Yahoo Finance v8 chart API."""
    symbol = urllib.parse.quote(item["symbol"], safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=2d"
    try:
        data = _fetch_json(url, timeout=6)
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


def write_json_response(handler, payload, status=200, include_cors=False):
    """Write a JSON HTTP response with no-store caching headers."""
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
    if include_cors:
        handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NEWS_DATA_FILE = os.path.join(BASE_DIR, "news_data.json")
NEWS_UPLOAD_DIR = os.path.join(BASE_DIR, "gambar_berita", "uploads")
MAX_NEWS_IMAGE_BYTES = 10 * 1024 * 1024
_NEWS_LOCK = threading.Lock()

_ALLOWED_IMAGE_EXTS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

DEFAULT_NEWS_ITEMS = [
    {
        "id": "default-1",
        "category": "BERITA BPMA",
        "description": "BPMA\u2013Aceh Energy Salurkan Bantuan Pangan Protein kepada 426 Anak dan Ibu Hamil di Bireuen",
        "image": "gambar_berita/berita_1.jpeg",
    },
    {
        "id": "default-2",
        "category": "BERITA BPMA",
        "description": "Ketika Sumur Rakyat Mendapat Kepastian",
        "image": "gambar_berita/berita_2.jpeg",
    },
    {
        "id": "default-3",
        "category": "BERITA BPMA",
        "description": "BPMA Perkuat Kemitraan Media, Nezar Patria Dorong Transformasi Bisnis Pers di Era AI",
        "image": "gambar_berita/berita_3.jpeg",
    },
    {
        "id": "default-4",
        "category": "BERITA BPMA",
        "description": "Kepala BPMA Paparkan Potensi dan Peluang Migas Aceh dalam Economic, Energy and Sustainability Forum 2026",
        "image": "gambar_berita/berita_4.jpeg",
    },
    {
        "id": "default-5",
        "category": "BERITA BPMA",
        "description": "Buka Peluang Investasi Migas Jangka Panjang, Kepala BPMA Bertemu Dubes RI untuk UEA di Abudhabi",
        "image": "gambar_berita/berita_5.jpeg",
    },
    {
        "id": "default-6",
        "category": "BERITA BPMA",
        "description": "BPMA Pacu Pengembangan Potensi Gas Aceh Blok Singkil dan Meulaboh.",
        "image": "gambar_berita/berita_6.jpeg",
    },
    {
        "id": "default-7",
        "category": "BERITA BPMA",
        "description": "Field Visit ke PGE, Mawardi Nur Dorong Peningkatan Produksi dan Manfaat Migas bagi Masyarakat Aceh",
        "image": "gambar_berita/berita_7.jpeg",
    },
    {
        "id": "default-8",
        "category": "BERITA BPMA",
        "description": "Dua Bulan Kepemimpinan, BPMA Cetak Milestone Pertama Percepatan Sumur Minyak Masyarakat Dua Koperasi dan Satu BUMD",
        "image": "gambar_berita/berita_8.jpeg",
    },
    {
        "id": "default-9",
        "category": "BERITA BPMA",
        "description": "Menjaga Ketahanan Energi dan Mendorong Manfaat Migas bagi Aceh",
        "image": "gambar_berita/berita_9.jpeg",
    },
    {
        "id": "default-10",
        "category": "BERITA BPMA",
        "description": "Lifting Kedua WK B 2026 Kembali Terlaksana, 86 Ribu Barel Kondensat PGE Disalurkan",
        "image": "gambar_berita/berita_10.jpeg",
    },
]


def _now_wib_str():
    """Return current WIB timestamp string for news metadata."""
    wib = timezone(timedelta(hours=7))
    return datetime.now(wib).strftime("%Y-%m-%d %H:%M WIB")


def _load_news_items():
    """Load news items from news_data.json, initializing defaults if missing."""
    if not os.path.exists(NEWS_DATA_FILE):
        items = [{**item, "updatedAt": _now_wib_str()} for item in DEFAULT_NEWS_ITEMS]
        _save_news_items(items)
        return items
    with open(NEWS_DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    if isinstance(data, list):
        return data
    return [{**item, "updatedAt": _now_wib_str()} for item in DEFAULT_NEWS_ITEMS]


def _save_news_items(items):
    """Persist news items atomically to news_data.json."""
    tmp_path = NEWS_DATA_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump({"items": items, "updatedAt": _now_wib_str()}, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, NEWS_DATA_FILE)


def _delete_uploaded_file(rel_path):
    """Delete an uploaded image file if it lives inside gambar_berita/uploads/."""
    if not rel_path or not isinstance(rel_path, str):
        return
    normalized = rel_path.replace("\\", "/").lstrip("/")
    if not normalized.startswith("gambar_berita/uploads/"):
        return
    abs_path = os.path.abspath(os.path.join(BASE_DIR, normalized))
    uploads_abs = os.path.abspath(NEWS_UPLOAD_DIR)
    if abs_path.startswith(uploads_abs + os.sep) and os.path.isfile(abs_path):
        try:
            os.remove(abs_path)
        except OSError:
            pass


def _save_uploaded_image(image_data, filename=""):
    """Decode base64/data-URL image and save it under gambar_berita/uploads/."""
    if not image_data or not isinstance(image_data, str):
        raise ValueError("Foto berita wajib diunggah.")

    ext = None
    b64_payload = image_data.strip()
    if b64_payload.startswith("data:"):
        header, _, b64_payload = b64_payload.partition(",")
        mime = header[5:].split(";")[0].strip().lower()
        ext = _ALLOWED_IMAGE_EXTS.get(mime)
        if not ext:
            raise ValueError("Format foto tidak didukung. Gunakan JPG, PNG, WEBP, atau GIF.")

    if not ext and filename:
        _, raw_ext = os.path.splitext(filename.lower())
        if raw_ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            ext = ".jpg" if raw_ext == ".jpeg" else raw_ext
    if not ext:
        ext = ".jpg"

    try:
        raw_bytes = base64.b64decode(b64_payload, validate=True)
    except Exception as exc:
        raise ValueError("Data foto tidak valid.") from exc

    if not raw_bytes:
        raise ValueError("File foto kosong.")
    if len(raw_bytes) > MAX_NEWS_IMAGE_BYTES:
        raise ValueError("Ukuran foto melebihi batas 10 MB.")

    os.makedirs(NEWS_UPLOAD_DIR, exist_ok=True)
    out_name = f"berita_{uuid.uuid4().hex[:12]}{ext}"
    out_path = os.path.join(NEWS_UPLOAD_DIR, out_name)
    with open(out_path, "wb") as f:
        f.write(raw_bytes)
    return f"gambar_berita/uploads/{out_name}"


def get_news_payload():
    """Return all stored news items and metadata."""
    with _NEWS_LOCK:
        items = _load_news_items()
    return {
        "live": True,
        "count": len(items),
        "signageLimit": 10,
        "items": items,
        "updatedAt": _now_wib_str(),
    }


def create_news_item(body):
    """Create a new news item at the top of the list."""
    description = str(body.get("description") or "").strip()
    category = str(body.get("category") or "BERITA BPMA").strip() or "BERITA BPMA"
    if not description:
        raise ValueError("Deskripsi berita wajib diisi.")

    image_path = _save_uploaded_image(body.get("imageData"), body.get("filename", ""))
    new_item = {
        "id": f"news-{uuid.uuid4().hex[:10]}",
        "category": category.upper(),
        "description": description,
        "image": image_path,
        "updatedAt": _now_wib_str(),
    }

    with _NEWS_LOCK:
        items = _load_news_items()
        items.insert(0, new_item)
        _save_news_items(items)
    return new_item


def update_news_item(item_id, body):
    """Update description, category, or photo of an existing news item."""
    with _NEWS_LOCK:
        items = _load_news_items()
        target = next((it for it in items if it.get("id") == item_id), None)
        if not target:
            return None

        if "description" in body:
            desc = str(body.get("description") or "").strip()
            if not desc:
                raise ValueError("Deskripsi berita tidak boleh kosong.")
            target["description"] = desc

        if "category" in body:
            cat = str(body.get("category") or "").strip()
            target["category"] = (cat or "BERITA BPMA").upper()

        if body.get("imageData"):
            new_image = _save_uploaded_image(body.get("imageData"), body.get("filename", ""))
            old_image = target.get("image")
            target["image"] = new_image
            _delete_uploaded_file(old_image)

        target["updatedAt"] = _now_wib_str()
        _save_news_items(items)
        return target


def delete_news_item(item_id):
    """Delete a news item by ID and remove its uploaded image if applicable."""
    with _NEWS_LOCK:
        items = _load_news_items()
        idx = next((i for i, it in enumerate(items) if it.get("id") == item_id), None)
        if idx is None:
            return False
        removed = items.pop(idx)
        _save_news_items(items)
    _delete_uploaded_file(removed.get("image"))
    return True


def reorder_news_items(ordered_ids):
    """Reorder news items according to a list of item IDs."""
    if not isinstance(ordered_ids, list):
        raise ValueError("Daftar urutan tidak valid.")
    with _NEWS_LOCK:
        items = _load_news_items()
        by_id = {it.get("id"): it for it in items}
        reordered = [by_id[iid] for iid in ordered_ids if iid in by_id]
        seen = {it.get("id") for it in reordered}
        reordered.extend(it for it in items if it.get("id") not in seen)
        _save_news_items(reordered)
        return reordered


TICKER_DATA_FILE = os.path.join(BASE_DIR, "ticker_data.json")
_TICKER_LOCK = threading.Lock()

DEFAULT_TICKER_ITEMS = [
    {
        "id": "ticker-default-1",
        "text": "Selamat datang di BPMA",
    },
    {
        "id": "ticker-default-2",
        "text": "Utamakan keselamatan dan kenyamanan bersama",
    },
    {
        "id": "ticker-default-3",
        "text": "Informasi resmi hadir di layar ini",
    },
    {
        "id": "ticker-default-4",
        "text": "Badan Pengelola Migas Aceh mengelola kegiatan usaha hulu minyak dan gas bumi di wilayah kewenangan Aceh.",
    },
    {
        "id": "ticker-default-5",
        "text": "Kunjungi website resmi BPMA di www.bpma.go.id untuk mendapatkan informasi dan publikasi terbaru.",
    },
    {
        "id": "ticker-default-6",
        "text": "BPMA terus mendukung pengelolaan sektor minyak dan gas bumi Aceh secara optimal dan berkelanjutan.",
    },
    {
        "id": "ticker-default-7",
        "text": "Keselamatan, kesehatan kerja, dan perlindungan lingkungan menjadi bagian penting dalam kegiatan operasional hulu migas.",
    },
    {
        "id": "ticker-default-8",
        "text": "Pengelolaan sumber daya minyak dan gas bumi di Aceh diharapkan memberikan manfaat bagi pembangunan daerah.",
    },
]


def _load_ticker_items():
    """Load running ticker items from ticker_data.json, initializing defaults if missing."""
    if not os.path.exists(TICKER_DATA_FILE):
        items = [{**item, "updatedAt": _now_wib_str()} for item in DEFAULT_TICKER_ITEMS]
        _save_ticker_items(items)
        return items
    with open(TICKER_DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    if isinstance(data, list):
        return data
    return [{**item, "updatedAt": _now_wib_str()} for item in DEFAULT_TICKER_ITEMS]


def _save_ticker_items(items):
    """Persist running ticker items atomically to ticker_data.json."""
    tmp_path = TICKER_DATA_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump({"items": items, "updatedAt": _now_wib_str()}, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, TICKER_DATA_FILE)


def get_ticker_payload():
    """Return all stored running ticker items and metadata."""
    with _TICKER_LOCK:
        items = _load_ticker_items()
    return {
        "live": True,
        "count": len(items),
        "items": items,
        "updatedAt": _now_wib_str(),
    }


def create_ticker_item(body):
    """Create a new running ticker item at the top of the list."""
    text = str(body.get("text") or "").strip()
    if not text:
        raise ValueError("Isi teks berjalan wajib diisi.")

    new_item = {
        "id": f"ticker-{uuid.uuid4().hex[:10]}",
        "text": text,
        "updatedAt": _now_wib_str(),
    }

    with _TICKER_LOCK:
        items = _load_ticker_items()
        items.insert(0, new_item)
        _save_ticker_items(items)
    return new_item


def update_ticker_item(item_id, body):
    """Update the text of an existing running ticker item."""
    with _TICKER_LOCK:
        items = _load_ticker_items()
        target = next((it for it in items if it.get("id") == item_id), None)
        if not target:
            return None

        if "text" in body:
            text = str(body.get("text") or "").strip()
            if not text:
                raise ValueError("Isi teks berjalan tidak boleh kosong.")
            target["text"] = text

        target["updatedAt"] = _now_wib_str()
        _save_ticker_items(items)
        return target


def delete_ticker_item(item_id):
    """Delete a running ticker item by ID (keeping at least one item)."""
    with _TICKER_LOCK:
        items = _load_ticker_items()
        idx = next((i for i, it in enumerate(items) if it.get("id") == item_id), None)
        if idx is None:
            return False
        if len(items) <= 1:
            raise ValueError("Minimal harus ada 1 teks berjalan.")
        items.pop(idx)
        _save_ticker_items(items)
    return True


def reorder_ticker_items(ordered_ids):
    """Reorder running ticker items according to a list of item IDs."""
    if not isinstance(ordered_ids, list):
        raise ValueError("Daftar urutan tidak valid.")
    with _TICKER_LOCK:
        items = _load_ticker_items()
        by_id = {it.get("id"): it for it in items}
        reordered = [by_id[iid] for iid in ordered_ids if iid in by_id]
        seen = {it.get("id") for it in reordered}
        reordered.extend(it for it in items if it.get("id") not in seen)
        _save_ticker_items(reordered)
        return reordered

