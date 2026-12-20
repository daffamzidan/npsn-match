"""Readable names for ALL-CAPS official school names.

"SMAN 1 KOTA CONTOH" -> "SMAN 1 Kota Contoh". Most official names are written
in capitals. This builds a copy for people to read and keeps the official
spelling untouched. Names already in mixed case were typed that way on purpose
and are left alone.
"""

from __future__ import annotations

import re

# School types, units and foundations that stay in capitals. The second block
# holds the abbreviations the general rules below cannot tell from words.
KEEP_CAPS = frozenset(
    {
        "SD", "SDN", "SDS", "SDI", "SDIT", "SDK", "SDLB", "MI", "MIN", "MIS", "MIT",
        "SMP", "SMPN", "SMPS", "SMPIT", "SMPK", "SMPLB",
        "SMA", "SMAN", "SMAS", "SMAIT", "SMAK", "SMALB", "SMU", "SMUN", "SLTP", "SLTA",
        "SMK", "SMKN", "SMKS", "SMKIT", "MA", "MAN", "MAS", "MAK", "SLB", "SPK", "PKBM",
        "UPT", "UPTD", "SATAP", "IT", "IC", "PGRI", "NU", "NW", "DDI", "YPK", "YPPK",
        "YPPGI", "PP", "CLC", "LC", "TI", "SPF", "BPK", "YPI", "KB", "TK", "RA",
        "GMIM", "GMIT", "GMIH", "YPPI", "PUI", "PAB", "TPI", "PSA", "OKU", "PIR",
        "AFD", "SMPI", "MINU", "MIM", "IIBS", "IP", "SI",
    }
)
# MTs keeps its lowercase "s".
SPECIAL = {"MTS": "MTs", "MTSN": "MTsN", "MTSS": "MTsS", "MTSI": "MTsI", "TGK": "Tgk"}
LOWER_WORDS = frozenset({"DAN", "DI", "OF"})
# After "AL-" the next word is capitalised (Al-Azhar); after any other word a short
# hyphenated tail is a suffix (Mubtadi-in, Beureu-eh).
ARTICLES = frozenset(
    {"AL", "AR", "AS", "AN", "AT", "AZ", "AD", "ADZ", "ASY", "ASH", "ATH", "EL", "ED", "ET"}
)
# Official lists mark private schools with an S (SMAS KRISTEN KENARI 3). Nobody
# says it that way, so the readable name starts with the plain level.
PRIVATE_PREFIXES = {
    "SDS": "SD", "SMPS": "SMP", "SMAS": "SMA", "SMKS": "SMK",
    "MIS": "MI", "MTSS": "MTs", "MAS": "MA",
}
ROMAN = re.compile(r"^(X{0,2})(IX|IV|V?I{0,3})$")
VOWELS = frozenset("AEIOU")
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")


def _word_before_hyphen(name: str, start: int) -> str:
    """The letters joined by "-" to the word at ``start`` ("MUBTADI" in "MUBTADI-IN"), else ""."""
    if start == 0 or name[start - 1] != "-":
        return ""
    begin = start - 1
    while begin > 0 and name[begin - 1].isalpha():
        begin -= 1
    return name[begin : start - 1]


def _case_word(word: str) -> str:
    if word in SPECIAL:
        return SPECIAL[word]
    if word in KEEP_CAPS or len(word) == 1 or ROMAN.match(word):
        return word
    if not VOWELS & set(word):
        return word  # BPK, SMPN: no vowels, so an abbreviation
    if word in LOWER_WORDS:
        return word.lower()
    return word[0] + word[1:].lower()


def drop_private_prefix(name: str) -> str:
    """"SMAS Kristen Kenari 3" -> "SMA Kristen Kenari 3"; other names unchanged."""
    first, _, rest = name.partition(" ")
    plain = PRIVATE_PREFIXES.get(first.upper())
    if plain is None or not rest:
        return name
    return f"{plain} {rest}"


def to_display_name(official_name: str) -> str:
    """"SMAS KRISTEN KENARI 3" -> "SMA Kristen Kenari 3"."""
    name = " ".join(official_name.replace("`", "'").split())
    if name != name.upper():
        return drop_private_prefix(name)

    def piece(match):
        # Letters after an apostrophe continue the word: QUR'AN -> Qur'an.
        head, *rest = match.group(0).split("'")
        before = _word_before_hyphen(name, match.start())
        if before and before not in ARTICLES and len(head) <= 3 and head not in KEEP_CAPS:
            cased = head.lower()
        else:
            cased = _case_word(head)
        return cased + "".join("'" + part.lower() for part in rest)

    result = WORD.sub(piece, name)
    return drop_private_prefix(result[:1].upper() + result[1:])
