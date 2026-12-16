"""Lightweight static + real-time commodity & weather proxy server for BPMA Digital Signage."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import urllib.parse

from signage_data import get_commodities_payload, get_weather_payload, write_json_response

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8000"))


class SignageHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/commodities":
            write_json_response(self, get_commodities_payload())
            return
        if parsed.path == "/api/weather":
            write_json_response(self, get_weather_payload())
            return
        super().do_GET()


if __name__ == "__main__":
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), SignageHandler)
    print(f"BPMA Digital Signage server running at http://localhost:{PORT}")
    httpd.serve_forever()
