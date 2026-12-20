"""All school names here are made up. City names are real places."""

import unittest

from tests import helpers
from sekolah_match import SchoolIndex, load_csv
from sekolah_match.matcher import RANK_ALL_WORDS, RANK_PREFIX, RANK_SAME_NAME, RANK_TYPO, place_words
from sekolah_match.table import School


class MatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = SchoolIndex(load_csv(helpers.SAMPLE))

    def npsns(self, query):
        return [m.school.npsn for m in self.index.search(query)]

    def test_spellings_find_the_same_school(self):
        for query in ("SMAN1 Contoh", "SMA N. 1 Contoh", "sma negeri 1 contoh", "SMAN 1 CONTOH"):
            with self.subTest(query=query):
                self.assertEqual(self.npsns(query)[0], "99990001")

    def test_numbers_match_exactly(self):
        self.assertNotIn("99990002", self.npsns("SMAN 1 Contoh"))
        self.assertEqual(self.npsns("SMAN 11 Contoh"), ["99990002"])

    def test_every_word_must_match_in_any_order(self):
        self.assertEqual(self.npsns("Contoh SMA Negeri 1 Barat"), ["99990004"])
        self.assertEqual(self.npsns("SMA Negeri 1 Contoh Timur"), [])

    def test_same_name_ranks_above_longer_names(self):
        results = self.index.search("SMAN 1 Contoh")
        self.assertEqual([m.school.npsn for m in results], ["99990001", "99990004"])
        self.assertEqual([m.rank for m in results], [RANK_SAME_NAME, RANK_ALL_WORDS])

    def test_last_word_may_be_a_prefix(self):
        results = self.index.search("SMAN 1 Cont")
        self.assertEqual({m.school.npsn for m in results}, {"99990001", "99990004"})
        self.assertTrue(all(m.rank == RANK_PREFIX for m in results))

    def test_whole_word_beats_prefix(self):
        npsns = self.npsns("Contoh")
        self.assertLess(npsns.index("99990001"), npsns.index("99990014"))

    def test_private_and_brand_spellings(self):
        self.assertEqual(
            set(self.npsns("SMA Kristen Kenari")), {"99990005", "99990006", "99990007"}
        )
        self.assertEqual(self.npsns("SMAS Kristen Kenari 3"), ["99990005"])
        self.assertEqual(self.npsns("SMAK Kenari 3"), ["99990005"])
        self.assertEqual(self.npsns("SDK Kenari 11"), ["99990008"])
        self.assertEqual(self.npsns("SD Kristen Kenari 11"), ["99990008"])
        self.assertEqual(self.npsns("SMA Bina Cendekia Junior College"), ["99990009"])
        self.assertEqual(self.npsns("SMAIT Nurul Contoh"), ["99990010"])

    def test_city_word_matches_the_kab_kota(self):
        self.assertEqual(self.npsns("SMA Kenari 3 Surabaya"), ["99990005"])
        self.assertEqual(
            set(self.npsns("Kenari Surabaya")), {"99990005", "99990006", "99990008"}
        )
        self.assertEqual(self.npsns("SMA Kenari 3 Malang"), [])
        self.assertEqual(self.npsns("Bina Cendekia Jakarta"), ["99990009"])

    def test_city_in_kab_kota_ranks_like_city_in_name(self):
        ranks = {m.school.npsn: m.rank for m in self.index.search("SMA Kristen Kenari Surabaya")}
        self.assertEqual(ranks["99990005"], ranks["99990006"])

    def test_same_name_in_two_places(self):
        self.assertEqual(set(self.npsns("SMAN 3 Malang")), {"99990011", "99990012"})
        self.assertIsNone(self.index.best_match("SMAN 3 Malang"))

    def test_vague_queries_return_nothing(self):
        for query in ("", "sm", "SMAN 1", "SMA Negeri", "SMAK 3"):
            with self.subTest(query=query):
                self.assertEqual(self.npsns(query), [])

    def test_one_typo_is_forgiven_only_when_nothing_else_matches(self):
        for query in ("SMAN 1 Contho", "SMAN 1 Cnotoh"):
            with self.subTest(query=query):
                results = self.index.search(query)
                self.assertEqual(results[0].school.npsn, "99990001")
                self.assertEqual(results[0].rank, RANK_TYPO)
        self.assertEqual(self.npsns("SMAN 2 Contho"), [])
        self.assertEqual(self.npsns("SMAN 1 Cntho"), [])  # two edits

    def test_typo_in_the_city(self):
        self.assertEqual(self.npsns("SMA Kenari 3 Surabya"), ["99990005"])

    def test_two_typos_are_too_many(self):
        self.assertEqual(self.npsns("SMA Kenrai 3 Surabya"), [])

    def test_exact_match_hides_typo_neighbours(self):
        index = SchoolIndex(
            [School("99990101", "SMA NEGERI 1 BANDUNG"), School("99990102", "SMA NEGERI 1 BANDING")]
        )
        self.assertEqual([m.school.npsn for m in index.search("SMAN 1 Bandung")], ["99990101"])

    def test_city_aliases(self):
        self.assertEqual(self.npsns("Bina Cendekia Jakbar"), ["99990009"])
        self.assertEqual(self.npsns("SMPN 7 Contoh Jogja"), ["99990013"])

    def test_best_match(self):
        self.assertEqual(self.index.best_match("smak kenari 3").npsn, "99990005")
        self.assertEqual(self.index.best_match("SMAN 1 Contoh").npsn, "99990001")
        self.assertIsNone(self.index.best_match("Kenari"))

    def test_place_words(self):
        self.assertEqual(place_words("Kota Adm. Jakarta Barat"), {"kota", "jakarta", "barat"})
        self.assertEqual(place_words("Kab. Bandung Barat"), {"kab", "kabupaten", "bandung", "barat"})
        # Kept although they look like noise or school words.
        self.assertIn("kota", place_words("Kabupaten Lima Puluh Kota"))
        self.assertEqual(place_words("Kabupaten Gunung Mas") - {"kab", "kabupaten"}, {"gunung", "ma"})
        self.assertTrue({"kep", "kepulauan"} <= place_words("Kabupaten Kep. Siau Tagulandang Biaro"))

    def test_limit(self):
        self.assertEqual(len(self.index.search("Contoh", limit=3)), 3)


if __name__ == "__main__":
    unittest.main()


class RegionFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = SchoolIndex(load_csv(helpers.SAMPLE))

    def npsns(self, query, **filters):
        return [m.school.npsn for m in self.index.search(query, **filters)]

    def test_filter_by_kab_kota(self):
        self.assertEqual(self.npsns("SMAN 3", kab_kota="Kota Malang"), ["99990011"])  # not vague in one city
        self.assertEqual(self.npsns("SMAN 3"), [])  # vague without a filter
        self.assertEqual(self.npsns("SMA Negeri 3 Malang", kab_kota="35.73"), ["99990011"])
        self.assertEqual(self.npsns("SMA Negeri 3 Malang", kab_kota="Kab. Malang"), ["99990012"])
        self.assertEqual(set(self.npsns("SMA Negeri 3 Malang", kab_kota="Malang")), {"99990011", "99990012"})
        self.assertEqual(set(self.npsns("Contoh", kab_kota=["Kota Bandung", "Kab. Bandung Barat"])),
                         {"99990001", "99990002", "99990003", "99990004"})

    def test_filter_by_provinsi(self):
        self.assertEqual(set(self.npsns("Kenari", provinsi="jatim")), {"99990005", "99990006", "99990007", "99990008"})
        self.assertEqual(self.npsns("Kenari", provinsi="Jawa Barat"), [])
        self.assertEqual(self.npsns("Contoh", provinsi="DIY", kab_kota="Kota Yogyakarta"), ["99990013"])

    def test_unknown_filter_is_an_error(self):
        with self.assertRaises(ValueError):
            self.index.search("Kenari", kab_kota="Narnia")
        with self.assertRaises(ValueError):
            self.index.search("Kenari", provinsi="Narnia")

    def test_kab_kota_of(self):
        schools = {s.npsn: s for s in self.index.schools}
        self.assertEqual(self.index.kab_kota_of(schools["99990009"]).kode, "31.73")
        self.assertEqual(self.index.kab_kota_of(schools["99990012"]).nama, "Kabupaten Malang")

    def test_nickname_in_query(self):
        self.assertEqual(self.npsns("SMA Kenari 3 Surabaya", kab_kota="Surabaya"), ["99990005"])


class PlaceAndTypingTests(unittest.TestCase):
    """Cases found by the 300k benchmark (tools/benchmark.py)."""

    @classmethod
    def setUpClass(cls):
        cls.index = SchoolIndex(
            [
                School("99990201", "SMP NEGERI 2", kab_kota="Kota Magelang"),
                School("99990202", "SMKS HARAPAN MITU", kab_kota="Kota Bandung"),
                School("99990203", "SD NEGERI 37 CONTOH", kab_kota="Kabupaten Gunung Mas"),
                School("99990204", "MAS PGRI CONTOH", kab_kota="Kabupaten Lima Puluh Kota"),
                School("99990205", "SD NEGERI 9 CONTOH", kab_kota="Kabupaten Kep. Siau Tagulandang Biaro"),
                School("99990206", "SMA NEGERI 1 CONTOH", kab_kota="Kota Bandung"),
                School("99990207", "SMA NEGERI 1 CONTOH", kab_kota="Kab. Bandung"),
                School("99990208", "MA NEGERI 2 CONTOH", kab_kota="Kota Bandung"),
            ]
        )

    def npsns(self, query):
        return [m.school.npsn for m in self.index.search(query)]

    def test_level_word_at_the_end_is_someone_typing(self):
        self.assertEqual(self.npsns("SMKS Harapan Mi"), ["99990202"])
        self.assertEqual(self.npsns("SMP Negeri 2 Ma"), ["99990201"])  # Magelang, by kab/kota
        self.assertEqual(self.npsns("SMP Negeri 2 Mage"), ["99990201"])
        self.assertEqual(self.npsns("MA Negeri 2"), [])  # still vague: a level at the start

    def test_city_words_that_look_like_other_things(self):
        self.assertEqual(self.npsns("SD Negeri 37 Contoh Gunung Mas"), ["99990203"])
        self.assertEqual(self.npsns("MAS PGRI Contoh Lima Puluh Kota"), ["99990204"])
        self.assertEqual(self.npsns("SD Negeri 9 Contoh Kepulauan Siau"), ["99990205"])
        self.assertEqual(self.npsns("SD Negeri 9 Contoh Kep Siau"), ["99990205"])

    def test_kota_and_kab_in_the_query(self):
        self.assertEqual(self.npsns("SMAN 1 Contoh Kota Bandung"), ["99990206"])
        self.assertEqual(self.npsns("SMAN 1 Contoh Kab Bandung"), ["99990207"])
        self.assertEqual(set(self.npsns("SMAN 1 Contoh Bandung")), {"99990206", "99990207"})


class FilteredShortQueryTests(unittest.TestCase):
    """A form that asks for the kab/kota first lets the school query be short."""

    @classmethod
    def setUpClass(cls):
        cls.index = SchoolIndex(
            [
                School("99990301", "SMA NEGERI 3", kab_kota="Kota Malang", provinsi="Jawa Timur"),
                School("99990302", "SMA NEGERI 3", kab_kota="Kabupaten Malang", provinsi="Jawa Timur"),
                School("99990303", "SMA NEGERI 31", kab_kota="Kota Malang", provinsi="Jawa Timur"),
            ]
        )

    def test_vague_without_a_filter(self):
        self.assertEqual(self.index.search("sman 3"), [])
        self.assertIsNone(self.index.best_match("sman 3"))

    def test_allowed_with_a_filter(self):
        found = [m.school.npsn for m in self.index.search("sman 3", kab_kota="Kota Malang")]
        self.assertEqual(found, ["99990301"])  # not SMA Negeri 31: numbers are never prefixes
        self.assertEqual(self.index.best_match("SMA N 3", kab_kota="kab malang").npsn, "99990302")
        self.assertEqual(len(self.index.search("sma", kab_kota="Kota Malang")), 2)
        self.assertEqual(self.index.search("  ", kab_kota="Kota Malang"), [])

