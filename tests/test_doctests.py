import doctest

from tests import helpers  # noqa: F401
from sekolah_match import matcher, normalize


def load_tests(loader, tests, ignore):
    tests.addTests(doctest.DocTestSuite(normalize))
    tests.addTests(doctest.DocTestSuite(matcher))
    return tests
