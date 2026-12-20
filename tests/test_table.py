import tempfile
import unittest
from pathlib import Path

from tests import helpers
from sekolah_match.table import TableError, load_csv, read_table


def write(text, name="t.csv"):
    folder = Path(tempfile.mkdtemp())
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


class TableTests(unittest.TestCase):
    def test_sample_loads(self):
        schools = load_csv(helpers.SAMPLE)
        self.assertEqual(len(schools), 14)
        self.assertEqual(schools[0].kab_kota, "Kota Bandung")
        self.assertEqual(schools[4].display_name, "SMA Kristen Kenari 3")

    def test_semicolon_and_own_column_names(self):
        path = write("NPSN;nama_sekolah;kabupaten\n99990001;SMA NEGERI 1 CONTOH;Kota Bandung\n")
        schools = load_csv(path, columns={"npsn": "NPSN", "nama": "nama_sekolah", "kab_kota": "kabupaten"})
        self.assertEqual((schools[0].npsn, schools[0].kab_kota), ("99990001", "Kota Bandung"))

    def test_missing_required_column(self):
        with self.assertRaises(TableError):
            load_csv(write("npsn,kab_kota\n99990001,Kota Bandung\n"))

    def test_bad_rows_are_reported_with_line_numbers(self):
        path = write("npsn,nama\n123,SMA A\n99990001,\n99990002,SMA B\n")
        table = read_table(path)
        self.assertEqual([s.npsn for s in table.schools], ["99990002"])
        self.assertEqual([p.line for p in table.problems], [2, 3])
        with self.assertRaises(TableError):
            load_csv(path)

    def test_duplicate_npsn_keeps_the_first_and_warns(self):
        path = write("npsn,nama\n99990001,SMA A\n99990001,SMA B\n")
        schools = load_csv(path)
        self.assertEqual([s.nama for s in schools], ["SMA A"])
        self.assertFalse(read_table(path).problems[0].fatal)


if __name__ == "__main__":
    unittest.main()


class RegionWarningTests(unittest.TestCase):
    def test_unknown_typo_and_ambiguous_kab_kota_warn_but_load(self):
        path = write(
            "npsn,nama,kab_kota,provinsi\n"
            "99990001,SMA A,Kota Surabaya,Jawa Timur\n"
            "99990002,SMA B,Surbaya,Jawa Timur\n"
            "99990003,SMA C,Narnia,\n"
            "99990004,SMA D,Malang,Jawa Timur\n"
            "99990005,SMA E,KAB. BANDUNG,Prov. Jawa Barat\n"
        )
        table = read_table(path)
        self.assertEqual(len(table.schools), 5)
        messages = {p.line: p.message for p in table.problems}
        self.assertEqual(sorted(messages), [3, 4, 5])
        self.assertIn("did you mean Kota Surabaya", messages[3])
        self.assertIn("not in the Kemendagri list", messages[4])
        self.assertIn("could mean Kabupaten Malang, Kota Malang", messages[5])
        self.assertFalse(any(p.fatal for p in table.problems))
        self.assertEqual(len(load_csv(path)), 5)

    def test_checks_can_be_turned_off(self):
        path = write("npsn,nama,kab_kota\n99990003,SMA C,Narnia\n")
        self.assertEqual(read_table(path, check_regions=False).problems, [])
