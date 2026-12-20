"""Turn the many ways people write an Indonesian school name into one form.

"SMAN 1 Depok", "SMA N. 1 Depok" and "SMA Negeri 1 Depok" all become
"sma negeri 1 depok". Two names are the same school name when their normal
forms are equal.
"""

from __future__ import annotations

import re

LEVELS = frozenset({"sd", "mi", "smp", "mts", "sma", "ma", "smk"})

# One written word that stands for several normal-form words.
ALIASES = {
    "sdn": ("sd", "negeri"),
    "smpn": ("smp", "negeri"),
    "sman": ("sma", "negeri"),
    "smkn": ("smk", "negeri"),
    "min": ("mi", "negeri"),
    "mtsn": ("mts", "negeri"),
    "man": ("ma", "negeri"),
    # The official lists write private schools as SMAS, SMPS, ...; people write
    # "SMA". "Swasta" is dropped everywhere, so both spellings meet at the level.
    "sds": ("sd",),
    "smps": ("smp",),
    "smas": ("sma",),
    "smks": ("smk",),
    "mis": ("mi",),
    "mtss": ("mts",),
    "mas": ("ma",),
    # Old names for the same levels.
    "smu": ("sma",),
    "sltp": ("smp",),
    # Brand-style abbreviations: SMAK = SMA Kristen/Katolik, SMAIT = SMA Islam Terpadu.
    "sdit": ("sd", "it"),
    "smpit": ("smp", "it"),
    "smait": ("sma", "it"),
    "smkit": ("smk", "it"),
    "sdk": ("sd", "k"),
    "smpk": ("smp", "k"),
    "smak": ("sma", "k"),
}

# Long forms some official names use ("Sekolah Menengah Atas Harapan").
PHRASES = (
    ("sekolah menengah atas", "sma"),
    ("sekolah menengah pertama", "smp"),
    ("sekolah menengah kejuruan", "smk"),
    ("sekolah dasar", "sd"),
    ("madrasah aliyah", "ma"),
    ("madrasah tsanawiyah", "mts"),
    ("madrasah ibtidaiyah", "mi"),
    ("islam terpadu", "it"),
)

_PHRASE_PATTERNS = tuple(
    (phrase, re.compile(rf"(^| ){phrase}(?= |$)"), rf"\g<1>{short}") for phrase, short in PHRASES
)
_LETTER_DIGIT = re.compile(r"([^\W\d_])(\d)")
_DIGIT_LETTER = re.compile(r"(\d)([^\W\d_])")
_WORD = re.compile(r"[^\W_]+")

STRUCTURAL_WORDS = LEVELS | {"negeri", "swasta"}

# Words that say what kind of school it is, not which one.
TYPE_WORDS = frozenset({"it", "k", "kr", "slta", "sekolah"})

# A query word also accepts these name words. The "K" in SMAK or SDK means
# Kristen or Katolik, and official lists also write "K." and "Kr.".
WORD_ALTERNATIVES = {
    "k": ("kristen", "katolik", "kr"),
    "kr": ("kristen", "k"),
    "kristen": ("k", "kr"),
    "katolik": ("k",),
}


def normalize_school_name(value: str) -> str:
    """Lowercase, split letters from digits, drop punctuation, expand aliases.

    >>> normalize_school_name("SMAN1 Kota Contoh")
    'sma negeri 1 kota contoh'
    """
    value = _LETTER_DIGIT.sub(r"\1 \2", value.lower())
    value = _DIGIT_LETTER.sub(r"\1 \2", value)
    value = " ".join(_WORD.findall(value))
    for phrase, pattern, replacement in _PHRASE_PATTERNS:
        if phrase in value:
            value = pattern.sub(replacement, value)
    result: list[str] = []
    for word in value.split():
        after_level = bool(result) and result[-1] in LEVELS
        if word in ALIASES:
            result.extend(ALIASES[word])
        elif word == "n" and after_level:
            result.append("negeri")
        elif word == "swasta" or (word == "s" and after_level):
            continue
        else:
            result.append(word)
    return " ".join(result)


def has_name_word(normalized: str) -> bool:
    """True when the name has a word beyond level, status and number.

    "sma negeri 1" has none: it fits thousands of schools.
    "sma negeri 1 contoh" has one ("contoh").
    """
    return any(
        len(word) >= 2
        and not word.isdigit()
        and word not in STRUCTURAL_WORDS
        and word not in TYPE_WORDS
        for word in normalized.split()
    )


def permits_typo(word: str) -> bool:
    """Only longer name words may be misspelled. Numbers and levels never."""
    return len(word) >= 5 and word.isalpha() and word not in STRUCTURAL_WORDS


def within_one_edit(left: str, right: str) -> bool:
    """One insertion, deletion, substitution, or swap of two neighbouring letters."""
    if left == right:
        return True
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        differences = [i for i, (a, b) in enumerate(zip(left, right)) if a != b]
        return len(differences) == 1 or (
            len(differences) == 2
            and differences[1] == differences[0] + 1
            and left[differences[0]] == right[differences[1]]
            and left[differences[1]] == right[differences[0]]
        )
    shorter, longer = sorted((left, right), key=len)
    for index, letter in enumerate(shorter):
        if letter != longer[index]:
            return shorter[index:] == longer[index + 1 :]
    return True
