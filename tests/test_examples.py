"""The recipes in examples/ keep working: run them the way a reader would."""

import csv
import importlib.util
import io
import json
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "tests" / "data" / "contoh-sekolah.csv"


def load_example(name):
    spec = importlib.util.spec_from_file_location(f"example_{name}", ROOT / "examples" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CleanColumnTests(unittest.TestCase):
    def test_example_export(self):
        clean = load_example("clean_column")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = clean.main([str(TABLE), str(ROOT / "examples" / "data" / "old-signups.csv"), "--city-column", "kota"])
        self.assertEqual(code, 0)
        self.assertIn("15 rows: 10 matched, 4 review, 1 not_found", err.getvalue())
        rows = {row["id"]: row for row in csv.DictReader(io.StringIO(out.getvalue()))}
        self.assertEqual(len(rows), 15)
        expected = {
            "1": ("matched", "99990001"),   # "Bandung" is two places; both searched
            "6": ("review", ""),            # "malang" is two places, each has an SMA Negeri 3
            "7": ("matched", "99990011"),   # "kota malang" settles it
            "8": ("matched", "99990012"),
            "9": ("matched", "99990013"),   # jogja
            "11": ("matched", "99990009"),  # jakbar
            "12": ("not_found", ""),
            "14": ("review", ""),           # found only in another city
        }
        for row_id, (status, npsn) in expected.items():
            self.assertEqual((rows[row_id]["status"], rows[row_id]["npsn"]), (status, npsn), row_id)
        self.assertIn("99990012", rows["6"]["kandidat"])
        self.assertEqual(rows["14"]["catatan"], "found only outside the given kab/kota")
        self.assertEqual(rows["7"]["kab_kota_kode"], "35.73")

    def test_missing_column(self):
        clean = load_example("clean_column")
        err = io.StringIO()
        with redirect_stderr(err):
            code = clean.main([str(TABLE), str(ROOT / "examples" / "data" / "old-signups.csv"), "--text-column", "school"])
        self.assertEqual(code, 2)
        self.assertIn("column not found: school", err.getvalue())


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server_module = load_example("server")
        index = server_module.SchoolIndex(server_module.load_csv(TABLE))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), server_module.make_handler(index))
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        try:
            with urlopen(self.base + path) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def test_search(self):
        status, body = self.get("/api/sekolah?q=" + quote("smak kenari 3"))
        self.assertEqual(status, 200)
        first = body["results"][0]
        self.assertEqual(first["npsn"], "99990005")
        self.assertEqual(first["nama"], "SMA Kristen Kenari 3")
        self.assertEqual((first["kab_kota"], first["kab_kota_kode"]), ("Kota Surabaya", "35.78"))

    def test_short_query_inside_one_kab_kota(self):
        _, body = self.get("/api/sekolah?q=" + quote("sman 3") + "&kab_kota=35.73")
        self.assertEqual([s["npsn"] for s in body["results"]], ["99990011"])
        _, body = self.get("/api/sekolah?q=" + quote("sman 3"))
        self.assertEqual(body["results"], [])  # vague without a place

    def test_too_short_and_bad_input(self):
        self.assertEqual(self.get("/api/sekolah?q=s"), (200, {"results": []}))
        status, body = self.get("/api/sekolah?q=kenari&kab_kota=Atlantis")
        self.assertEqual(status, 400)
        self.assertIn("Atlantis", body["error"])
        self.assertEqual(self.get("/api/sekolah?q=kenari&limit=abc")[0], 400)
        self.assertEqual(self.get("/api/nothing")[0], 404)

    def test_dropdown_lists(self):
        _, body = self.get("/api/provinsi")
        self.assertEqual(len(body["results"]), 38)
        _, body = self.get("/api/kab-kota?provinsi=34")
        self.assertEqual([k["kode"] for k in body["results"]], ["34.01", "34.02", "34.03", "34.04", "34.71"])
        self.assertEqual(self.get("/api/kab-kota?provinsi=Atlantis")[0], 400)

    def test_page(self):
        with urlopen(self.base + "/") as response:
            page = response.read().decode("utf-8")
        self.assertIn('id="kab-kota"', page)
        self.assertIn("/api/sekolah", page)


if __name__ == "__main__":
    unittest.main()
