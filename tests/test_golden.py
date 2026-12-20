"""This Python version gives every answer in golden/cases.json.

Ports to other languages run the same file. If a change here makes this
test fail on purpose, regenerate it with tools/make_golden.py and review
the diff: every changed answer is a behaviour change for all ports.
"""

import json
import unittest

from tests import helpers
from sekolah_match import SchoolIndex, find_kab_kota, resolve_kab_kota, resolve_provinsi, to_display_name
from sekolah_match.normalize import has_name_word, normalize_school_name, permits_typo, within_one_edit
from sekolah_match.table import School

CASES = json.loads((helpers.ROOT / "golden" / "cases.json").read_text(encoding="utf-8"))


def code(item):
    return item.kode if item else None


class GoldenTests(unittest.TestCase):
    def test_text_functions(self):
        for section, function in (
            ("normalize", normalize_school_name),
            ("display_name", to_display_name),
            ("permits_typo", permits_typo),
            ("has_name_word", has_name_word),
        ):
            for case in CASES[section]:
                with self.subTest(section=section, input=case["input"]):
                    self.assertEqual(function(case["input"]), case["expected"])
        for case in CASES["within_one_edit"]:
            with self.subTest(a=case["a"], b=case["b"]):
                self.assertEqual(within_one_edit(case["a"], case["b"]), case["expected"])

    def test_regions(self):
        for case in CASES["kab_kota"]:
            provinsi = case.get("provinsi")
            with self.subTest(input=case["input"], provinsi=provinsi):
                self.assertEqual([k.kode for k in find_kab_kota(case["input"], provinsi)], case["find"])
                self.assertEqual(code(resolve_kab_kota(case["input"], provinsi)), case["resolve"])
        for case in CASES["provinsi"]:
            with self.subTest(input=case["input"]):
                self.assertEqual(code(resolve_provinsi(case["input"])), case["expected"])

    def test_search(self):
        for group in CASES["search_sets"]:
            index = SchoolIndex(School(**school) for school in group["schools"])
            for case in group["search"]:
                filters = {k: case[k] for k in ("kab_kota", "provinsi", "limit") if k in case}
                with self.subTest(set=group["name"], query=case["query"], **filters):
                    if case.get("error"):
                        with self.assertRaises(ValueError):
                            index.search(case["query"], **filters)
                    else:
                        found = [[m.school.npsn, m.rank] for m in index.search(case["query"], **filters)]
                        self.assertEqual(found, case["expected"])
            for case in group["best_match"]:
                filters = {k: case[k] for k in ("kab_kota", "provinsi") if k in case}
                with self.subTest(set=group["name"], best_match=case["query"], **filters):
                    school = index.best_match(case["query"], **filters)
                    self.assertEqual(school.npsn if school else None, case["expected"])

    def test_file_is_current(self):
        # Every input in the generator is in the file, with today's answers.
        import importlib.util

        spec = importlib.util.spec_from_file_location("make_golden", helpers.ROOT / "tools" / "make_golden.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(json.loads(module.render(module.build())), CASES)


if __name__ == "__main__":
    unittest.main()
