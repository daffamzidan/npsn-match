import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from tests import helpers
from sekolah_match.__main__ import main


class CliTests(unittest.TestCase):
    def test_search(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([str(helpers.SAMPLE), "smak kenari 3 surabaya"])
        self.assertEqual(code, 0)
        self.assertIn("99990005  SMA Kristen Kenari 3  (Kota Surabaya, Jawa Timur)", out.getvalue())

    def test_map(self):
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("SMAN 1 contoh\nKenari\n")), redirect_stdout(out):
            code = main([str(helpers.SAMPLE), "--map"])
        self.assertEqual(code, 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[1], "SMAN 1 contoh,99990001,SMA NEGERI 1 CONTOH")
        self.assertEqual(lines[2], "Kenari,,")


if __name__ == "__main__":
    unittest.main()
