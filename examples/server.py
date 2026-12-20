"""Recipes 2 and 3: a school search endpoint, and a sign-up form that uses it.

    python examples/server.py sekolah.csv --port 8000
    open http://localhost:8000/                       # the sign-up form (recipe 3)

Endpoints (JSON):

    GET /api/sekolah?q=sman 1 con&kab_kota=32.73&limit=10
    GET /api/provinsi
    GET /api/kab-kota?provinsi=32

Standard library only, so it runs anywhere. In a real app, put the same
three handlers in your framework (see docs/recipes.md). The important part
is the same everywhere: build the index ONCE at startup, then reuse it.
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Tuple
from urllib.parse import parse_qs, urlparse

# Lets the example run from a clone without installing; drop it in your project.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sekolah_match import SchoolIndex, kab_kota_list, load_csv, provinces  # noqa: E402

PAGE = Path(__file__).resolve().parent / "signup.html"
MAX_LIMIT = 50


def search_schools(index: SchoolIndex, params: dict) -> Tuple[int, dict]:
    """GET /api/sekolah. Returns (HTTP status, JSON body)."""
    query = params.get("q", "").strip()
    kab_kota = params.get("kab_kota") or None
    provinsi = params.get("provinsi") or None
    try:
        limit = max(1, min(int(params.get("limit", 10)), MAX_LIMIT))
    except ValueError:
        return 400, {"error": "limit must be a number"}
    # Too short to mean anything; saves work while someone starts typing.
    if len(query) < 2:
        return 200, {"results": []}
    try:
        matches = index.search(query, limit=limit, kab_kota=kab_kota, provinsi=provinsi)
    except ValueError as error:  # unknown kab_kota or provinsi
        return 400, {"error": str(error)}
    results = []
    for match in matches:
        school = match.school
        place = index.kab_kota_of(school)
        results.append(
            {
                "npsn": school.npsn,
                "nama": school.display_name,
                "kab_kota": place.nama if place else school.kab_kota,
                "kab_kota_kode": place.kode if place else None,
                "provinsi": place.provinsi.nama if place else school.provinsi,
            }
        )
    return 200, {"results": results}


def list_provinsi(params: dict) -> Tuple[int, dict]:
    """GET /api/provinsi: for the first dropdown."""
    return 200, {"results": [{"kode": p.kode, "nama": p.nama} for p in provinces()]}


def list_kab_kota(params: dict) -> Tuple[int, dict]:
    """GET /api/kab-kota?provinsi=32: for the second dropdown."""
    try:
        items = kab_kota_list(params.get("provinsi") or None)
    except ValueError as error:
        return 400, {"error": str(error)}
    return 200, {"results": [{"kode": k.kode, "nama": k.nama, "jenis": k.jenis} for k in items]}


def make_handler(index: SchoolIndex):
    routes = {
        "/api/sekolah": lambda params: search_schools(index, params),
        "/api/provinsi": list_provinsi,
        "/api/kab-kota": list_kab_kota,
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (http.server's name)
            url = urlparse(self.path)
            if url.path in ("/", "/signup.html"):
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            route = routes.get(url.path)
            if route is None:
                return self._send(404, b'{"error": "not found"}', "application/json")
            params = {key: values[-1] for key, values in parse_qs(url.query).items()}
            status, body = route(params)
            self._send(status, json.dumps(body, ensure_ascii=False).encode("utf-8"), "application/json")

        def _send(self, status: int, body: bytes, content_type: str):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            # Region lists never change while the server runs; let browsers keep them.
            if self.path.startswith(("/api/provinsi", "/api/kab-kota")) and status == 200:
                self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):  # quieter than the default
            pass

    return Handler


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="School search endpoint + sign-up form demo.")
    parser.add_argument("table", help="the official school list, CSV in the standard format")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    # Once, at startup. Every request reuses it; searching is safe from many threads.
    index = SchoolIndex(load_csv(args.table))
    server = ThreadingHTTPServer((args.host, args.port), make_handler(index))
    print(f"{len(index):,} schools; open http://{args.host}:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
