"""Vercel Serverless Function for BPMA news feed (/api/news)."""

from http.server import BaseHTTPRequestHandler
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from signage_data import get_news_payload, write_json_response


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        write_json_response(self, get_news_payload(), include_cors=True)
