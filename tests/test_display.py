"""All school names here are made up."""

import unittest

from tests import helpers  # noqa: F401
from sekolah_match.display import to_display_name


class DisplayNameTests(unittest.TestCase):
    def test_all_caps_names_become_readable(self):
        for raw, expected in (
            ("SMA NEGERI 1 CONTOH", "SMA Negeri 1 Contoh"),
            ("SMAN 1 KOTA CONTOH", "SMAN 1 Kota Contoh"),
            ("SMAS KRISTEN 1 BPK KENARI", "SMA Kristen 1 BPK Kenari"),
            ("MTSS DARUL CONTOH", "MTs Darul Contoh"),
            ("MTSN 1 CONTOH", "MTsN 1 Contoh"),
            ("MAS BUNGA AL QUR`AN", "MA Bunga Al Qur'an"),
            ("SMA ISLAM AL-HIKMAH 8", "SMA Islam Al-Hikmah 8"),
            ("MTSS DAARUL MUBTADI-IN", "MTs Daarul Mubtadi-in"),
            ("SMP NEGERI I CONTOH", "SMP Negeri I Contoh"),
            ("SD N CONTOH II", "SD N Contoh II"),
            ("MIS TGK. CHIEK DI CONTOH", "MI Tgk. Chiek di Contoh"),
            ("PKBM HARAPAN SCHOOL OF LIFE", "PKBM Harapan School of Life"),
            ("SD GMIM 1 CONTOH", "SD GMIM 1 Contoh"),
            ("UPTD  SMP NEGERI 1 TANJUNG CONTOH ", "UPTD SMP Negeri 1 Tanjung Contoh"),
            ("SMA SANTO ANDRÉ", "SMA Santo André"),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(to_display_name(raw), expected)

    def test_mixed_case_is_kept_but_private_s_is_dropped(self):
        self.assertEqual(to_display_name("MTsN 1 Contoh"), "MTsN 1 Contoh")
        self.assertEqual(to_display_name("SDS Kristen I BPK Kenari"), "SD Kristen I BPK Kenari")
        self.assertEqual(to_display_name("SMAS"), "SMAS")


if __name__ == "__main__":
    unittest.main()
