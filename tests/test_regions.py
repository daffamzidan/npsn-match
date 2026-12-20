import io
import unittest
from contextlib import redirect_stdout

from tests import helpers  # noqa: F401
from sekolah_match import wilayah
from sekolah_match.regions import (
    find_kab_kota,
    get_kab_kota,
    kab_kota_list,
    provinces,
    resolve_kab_kota,
    resolve_provinsi,
)


class RegionTableTests(unittest.TestCase):
    def test_counts_match_the_decree(self):
        self.assertEqual(len(provinces()), 38)
        items = kab_kota_list()
        self.assertEqual(len(items), 514)
        self.assertEqual(sum(item.jenis == "kabupaten" for item in items), 416)
        self.assertEqual(sum(item.jenis == "kota" for item in items), 98)
        self.assertEqual(len({item.kode for item in items}), 514)

    def test_codes_are_consistent(self):
        for item in kab_kota_list():
            with self.subTest(item=item.nama):
                self.assertTrue(item.kode.startswith(item.provinsi.kode + "."))
                self.assertEqual(item.jenis == "kota", int(item.kode[3:]) >= 70)
                self.assertTrue(item.nama.startswith(("Kabupaten ", "Kota ")))

    def test_known_entries(self):
        self.assertEqual(get_kab_kota("35.78").nama, "Kota Surabaya")
        self.assertEqual(get_kab_kota("32.04").nama, "Kabupaten Bandung")
        self.assertEqual(get_kab_kota("31.73").short_name, "Jakarta Barat")
        self.assertEqual(get_kab_kota("31.73").provinsi.nama, "Daerah Khusus Ibukota Jakarta")
        self.assertIsNone(get_kab_kota("99.99"))


class ResolveKabKotaTests(unittest.TestCase):
    def test_spellings(self):
        for text, code in (
            ("Kota Surabaya", "35.78"),
            ("KOTA SURABAYA", "35.78"),
            ("Surabaya", "35.78"),
            ("KAB. BANDUNG", "32.04"),
            ("Kab Bandung", "32.04"),
            ("Kabupaten Bandung", "32.04"),
            ("Kota Adm. Jakarta Pusat", "31.71"),
            ("Jakarta Pusat", "31.71"),
            ("Kab. Adm. Kep. Seribu", "31.01"),
            ("Fakfak", "92.03"),
            ("Kabupaten Tolitoli", "72.04"),
            ("Kota Baubau", "74.72"),
            ("35.78", "35.78"),
        ):
            with self.subTest(text=text):
                self.assertEqual(resolve_kab_kota(text).kode, code)

    def test_nicknames(self):
        self.assertEqual(resolve_kab_kota("jakbar").kode, "31.73")
        self.assertEqual(resolve_kab_kota("Jogja").nama, "Kota Yogyakarta")
        self.assertEqual(resolve_kab_kota("solo").nama, "Kota Surakarta")
        self.assertEqual(resolve_kab_kota("tangsel").nama, "Kota Tangerang Selatan")

    def test_ambiguous_names_return_every_option(self):
        self.assertEqual([k.nama for k in find_kab_kota("Malang")], ["Kabupaten Malang", "Kota Malang"])
        self.assertIsNone(resolve_kab_kota("Malang"))
        self.assertEqual(resolve_kab_kota("Kota Malang").kode, "35.73")

    def test_provinsi_narrows(self):
        # Both are in Jawa Timur, so the provinsi does not settle "Malang".
        self.assertEqual(len(find_kab_kota("Malang", provinsi="jatim")), 2)
        self.assertEqual(find_kab_kota("Surabaya", provinsi="Jawa Barat"), [])

    def test_one_typo(self):
        self.assertEqual(resolve_kab_kota("Surbaya").kode, "35.78")
        self.assertIsNone(resolve_kab_kota("Surbaya", allow_typo=False))
        self.assertEqual(find_kab_kota("Narnia"), [])
        self.assertEqual(find_kab_kota(""), [])


class ResolveProvinsiTests(unittest.TestCase):
    def test_names_codes_and_aliases(self):
        for text, code in (
            ("Jawa Barat", "32"),
            ("Prov. Jawa Barat", "32"),
            ("jabar", "32"),
            ("32", "32"),
            ("DKI Jakarta", "31"),
            ("Prov. D.K.I. Jakarta", "31"),
            ("D.I. Yogyakarta", "34"),
            ("DIY", "34"),
            ("NTT", "53"),
            ("Papua Barat Daya", "96"),
        ):
            with self.subTest(text=text):
                self.assertEqual(resolve_provinsi(text).kode, code)
        self.assertIsNone(resolve_provinsi("Narnia"))

    def test_dropdown_list(self):
        names = [k.nama for k in kab_kota_list("DIY")]
        self.assertEqual(len(names), 5)
        self.assertIn("Kota Yogyakarta", names)
        with self.assertRaises(ValueError):
            kab_kota_list("Narnia")


class RegionCliTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wilayah.main(list(args))
        return code, out.getvalue()

    def test_lookup(self):
        self.assertEqual(self.run_cli("KAB. BANDUNG"), (0, "32.04  Kabupaten Bandung  (Jawa Barat)\n"))

    def test_list(self):
        code, out = self.run_cli("--list", "--provinsi", "DIY")
        self.assertEqual((code, len(out.splitlines())), (0, 5))


if __name__ == "__main__":
    unittest.main()
