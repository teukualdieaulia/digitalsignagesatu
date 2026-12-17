"""Lightweight static + real-time commodity & weather proxy server for BPMA Digital Signage."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import urllib.parse

from signage_data import (
    create_news_item,
    create_ticker_item,
    delete_news_item,
    delete_ticker_item,
    get_commodities_payload,
    get_news_payload,
    get_ticker_payload,
    get_weather_payload,
    reorder_news_items,
    reorder_ticker_items,
    update_news_item,
    update_ticker_item,
    write_json_response,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8000"))
MAX_JSON_BODY_BYTES = 16 * 1024 * 1024


class SignageHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        parsed_path = urllib.parse.urlparse(getattr(self, "path", "")).path
        if parsed_path in ("/", "/index.html", "/admin", "/admin/", "/admin.html"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_JSON_BODY_BYTES:
            raise ValueError("Ukuran permintaan tidak valid.")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/admin" or parsed.path == "/admin/":
            self.path = "/admin.html"
            super().do_GET()
            return
        if parsed.path == "/api/commodities":
            write_json_response(self, get_commodities_payload())
            return
        if parsed.path == "/api/weather":
            write_json_response(self, get_weather_payload())
            return
        if parsed.path == "/api/news":
            write_json_response(self, get_news_payload())
            return
        if parsed.path == "/api/ticker":
            write_json_response(self, get_ticker_payload())
            return
        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json_body()
            if parsed.path == "/api/news":
                item = create_news_item(body)
                write_json_response(self, {"ok": True, "item": item}, status=201)
                return
            if parsed.path == "/api/news/reorder":
                items = reorder_news_items(body.get("ids"))
                write_json_response(self, {"ok": True, "items": items})
                return
            if parsed.path == "/api/ticker":
                item = create_ticker_item(body)
                write_json_response(self, {"ok": True, "item": item}, status=201)
                return
            if parsed.path == "/api/ticker/reorder":
                items = reorder_ticker_items(body.get("ids"))
                write_json_response(self, {"ok": True, "items": items})
                return
            write_json_response(self, {"ok": False, "error": "Endpoint tidak ditemukan."}, status=404)
        except ValueError as exc:
            write_json_response(self, {"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            write_json_response(self, {"ok": False, "error": str(exc)}, status=500)

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/news/"):
            item_id = urllib.parse.unquote(parsed.path[len("/api/news/"):]).strip("/")
            not_found_msg = "Berita tidak ditemukan."
            updater = update_news_item
        elif parsed.path.startswith("/api/ticker/"):
            item_id = urllib.parse.unquote(parsed.path[len("/api/ticker/"):]).strip("/")
            not_found_msg = "Teks berjalan tidak ditemukan."
            updater = update_ticker_item
        else:
            write_json_response(self, {"ok": False, "error": "Endpoint tidak ditemukan."}, status=404)
            return

        try:
            body = self._read_json_body()
            updated = updater(item_id, body)
            if not updated:
                write_json_response(self, {"ok": False, "error": not_found_msg}, status=404)
                return
            write_json_response(self, {"ok": True, "item": updated})
        except ValueError as exc:
            write_json_response(self, {"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            write_json_response(self, {"ok": False, "error": str(exc)}, status=500)

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/news/"):
            item_id = urllib.parse.unquote(parsed.path[len("/api/news/"):]).strip("/")
            not_found_msg = "Berita tidak ditemukan."
            deleter = delete_news_item
        elif parsed.path.startswith("/api/ticker/"):
            item_id = urllib.parse.unquote(parsed.path[len("/api/ticker/"):]).strip("/")
            not_found_msg = "Teks berjalan tidak ditemukan."
            deleter = delete_ticker_item
        else:
            write_json_response(self, {"ok": False, "error": "Endpoint tidak ditemukan."}, status=404)
            return

        try:
            if not deleter(item_id):
                write_json_response(self, {"ok": False, "error": not_found_msg}, status=404)
                return
            write_json_response(self, {"ok": True})
        except ValueError as exc:
            write_json_response(self, {"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            write_json_response(self, {"ok": False, "error": str(exc)}, status=500)


if __name__ == "__main__":
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), SignageHandler)
    print(f"BPMA Digital Signage server running at http://localhost:{PORT}")
    httpd.serve_forever()
