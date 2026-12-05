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
        self.assertEqual(place_words("Kota Adm. Jakarta Barat"), {"jakarta", "barat"})
        self.assertEqual(place_words("Kab. Bandung Barat"), {"bandung", "barat"})

    def test_limit(self):
        self.assertEqual(len(self.index.search("Contoh", limit=3)), 3)


if __name__ == "__main__":
    unittest.main()
