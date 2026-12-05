"""All school names here are made up."""

import unittest

from tests import helpers  # noqa: F401
from sekolah_match.normalize import (
    has_name_word,
    normalize_school_name,
    permits_typo,
    within_one_edit,
)


class NormalizeTests(unittest.TestCase):
    def test_spellings_meet_in_one_form(self):
        for raw, expected in (
            ("  SMAN1  Contoh ", "sma negeri 1 contoh"),
            ("SMA N. 1 CONTOH", "sma negeri 1 contoh"),
            ("SMA Negeri 1 Contoh", "sma negeri 1 contoh"),
            ("SMPN-11", "smp negeri 11"),
            ("MAN 2", "ma negeri 2"),
            ("MTsN2 Contoh", "mts negeri 2 contoh"),
            ("SMA S Harapan Contoh", "sma harapan contoh"),
            ("SMA Swasta Harapan Contoh", "sma harapan contoh"),
            ("SMAS KRISTEN KENARI 3", "sma kristen kenari 3"),
            ("SMAK Kenari 3", "sma k kenari 3"),
            ("SD Kr. KENARI 11", "sd kr kenari 11"),
            ("MTsS Al Hikmah Contoh", "mts al hikmah contoh"),
            ("SMAIT Nurul Contoh", "sma it nurul contoh"),
            ("SMA Islam Terpadu Nurul Contoh", "sma it nurul contoh"),
            ("Sekolah Menengah Atas Bina Cendekia", "sma bina cendekia"),
            ("Madrasah Aliyah Negeri 2", "ma negeri 2"),
            ("SMA Al-Hikmah", "sma al hikmah"),
            ("SMA Santo André", "sma santo andré"),
            ("SMU 1 Contoh", "sma 1 contoh"),
            ("SLTP 2 Contoh", "smp 2 contoh"),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(normalize_school_name(raw), expected)

    def test_n_and_s_only_mean_negeri_and_swasta_after_a_level(self):
        self.assertEqual(normalize_school_name("SMA N Contoh"), "sma negeri contoh")
        self.assertEqual(normalize_school_name("Kampung N Contoh"), "kampung n contoh")
        self.assertEqual(normalize_school_name("Kampung S Contoh"), "kampung s contoh")

    def test_name_word(self):
        self.assertFalse(has_name_word("sma negeri 1"))
        self.assertFalse(has_name_word("sma k 1"))
        self.assertTrue(has_name_word("sma negeri 1 contoh"))

    def test_one_edit(self):
        for word in ("bandng", "bandnug", "bandungg", "bandang"):
            self.assertTrue(within_one_edit(word, "bandung"), word)
        self.assertFalse(within_one_edit("jakarta", "bandung"))
        self.assertFalse(within_one_edit("bndng", "bandung"))

    def test_typos_only_in_long_name_words(self):
        self.assertTrue(permits_typo("bandung"))
        self.assertFalse(permits_typo("abcd"))
        self.assertFalse(permits_typo("negeri"))
        self.assertFalse(permits_typo("12345"))


if __name__ == "__main__":
    unittest.main()
