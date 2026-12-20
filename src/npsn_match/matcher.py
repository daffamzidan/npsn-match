"""Find schools from what a person types.

How a query is matched:

1. The query and every school name go through ``normalize_school_name``.
2. Every query word must be found, in any order:
   - as a word of the school name ("k" also accepts "kristen" and "katolik"),
   - or as a word of the school's kab/kota ("surabaya" for "Kota Surabaya"),
   - or, for the last word only, as the start of a name or city word
     ("band" -> "bandung").
   Numbers must match exactly, so "1" never finds "11".
3. Results are ranked:
   3 = same name; 2 = every word whole; 1 = the last word was a prefix.
4. Only when nothing matches, one long word (5+ letters) may be one typo away
   ("bandng" -> "bandung"). Those results get rank 0.
5. ``kab_kota=`` and ``provinsi=`` narrow the search to one place. Each school's
   kab_kota text is read against the official Kemendagri list for this.
"""

from __future__ import annotations

import bisect
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Set, Union

from .normalize import (
    LEVELS,
    STRUCTURAL_WORDS,
    WORD_ALTERNATIVES,
    has_name_word,
    normalize_school_name,
    permits_typo,
    within_one_edit,
)
from .regions import KabKota, Provinsi, get_kab_kota, kab_kota_codes, query_aliases, resolve_kab_kota, resolve_provinsi
from .table import School, load_csv

# Leading words of a kab/kota name that say what kind of place it is. A query
# word "kota" or "kab" is satisfied by a school in a kota or kabupaten.
PLACE_KINDS = {"kota": ("kota",), "kab": ("kab", "kabupaten"), "kabupaten": ("kab", "kabupaten")}
PLACE_NOISE = frozenset({"adm", "administrasi"})

RANK_SAME_NAME = 3
RANK_ALL_WORDS = 2
RANK_PREFIX = 1
RANK_TYPO = 0

# Below this many candidates, checking each school beats intersecting word sets.
SHORT_LIST = 2000


@dataclass(frozen=True)
class Match:
    school: School
    rank: int


def place_words(kab_kota: str) -> Set[str]:
    """The words a query may use for a kab/kota.

    {"kota", "surabaya"} for "Kota Surabaya"; {"kota", "jakarta", "barat"} for
    "Kota Adm. Jakarta Barat". Words go through the same normalization as
    queries, so "Gunung Mas" stays findable as "gunung mas". "Kota" in the
    middle of a name ("Lima Puluh Kota") is part of the name and is kept.
    """
    words = set()
    leading = True
    for word in normalize_school_name(kab_kota).split():
        if leading and (word in PLACE_KINDS or word in PLACE_NOISE):
            words.update(PLACE_KINDS.get(word, ()))
            continue
        leading = False
        if word == "kep":
            words.update(("kep", "kepulauan"))
        elif not word.isdigit():
            words.add(word)
    return words


def _deletions(word: str) -> Set[str]:
    return {word[:i] + word[i + 1 :] for i in range(len(word))}


class _TypoIndex:
    """Finds the words within one edit of a query word without scanning them all.

    Each word is stored under itself and every one-letter deletion of it. Two
    words one edit apart always share one of those keys. Most keys lead to a
    single word, so a key holds a plain string until a second word arrives.
    """

    def __init__(self, words: Iterable[str]):
        keys: Dict[str, object] = {}
        for word in words:
            if len(word) >= 4 and word.isalpha() and word not in STRUCTURAL_WORDS:
                for key in _deletions(word) | {word}:
                    held = keys.get(key)
                    if held is None:
                        keys[key] = word
                    elif isinstance(held, str):
                        if held != word:
                            keys[key] = (held, word)
                    elif word not in held:
                        keys[key] = held + (word,)
        self._keys = keys

    def near(self, word: str) -> Set[str]:
        found: Set[str] = set()
        for key in _deletions(word) | {word}:
            held = self._keys.get(key)
            if held is None:
                continue
            if isinstance(held, str):
                found.add(held)
            else:
                found.update(held)
        return {candidate for candidate in found if within_one_edit(word, candidate)}


def _prefix_allowed(words: List[str], index: int) -> bool:
    """Only the last word may be unfinished, and never a number.

    A level word after other words is likely the start of a name:
    "smp negeri 2 ma" is someone typing "Magelang", not Madrasah Aliyah.
    """
    word = words[index]
    if index != len(words) - 1 or word.isdigit() or word in ("negeri", "swasta"):
        return False
    return word not in LEVELS or index > 0


def _prefix_range(vocabulary: List[str], word: str) -> List[str]:
    start = bisect.bisect_left(vocabulary, word)
    end = bisect.bisect_left(vocabulary, word + "\U0010ffff")
    return vocabulary[start:end]


class SchoolIndex:
    """An in-memory search index over a list of schools.

    >>> index = SchoolIndex([School("12345678", "SMA NEGERI 1 KOTA CONTOH")])
    >>> [m.school.npsn for m in index.search("sman 1 contoh")]
    ['12345678']
    """

    def __init__(self, schools: Iterable[School], city_aliases: Optional[Dict[str, str]] = None):
        self.schools: List[School] = list(schools)
        # {"jakbar": "jakarta barat", "jogja": "yogyakarta", ...}
        self.city_aliases = query_aliases() if city_aliases is None else city_aliases
        self._by_kode: Dict[str, Set[int]] = {}
        self._kode: List[Optional[str]] = []
        resolved: Dict[tuple, Optional[str]] = {}
        self._position_by_npsn = {school.npsn: position for position, school in enumerate(self.schools)}
        self._names: List[str] = []
        self._name_words: List[tuple] = []
        self._place_words: List[frozenset] = []
        places_by_text: Dict[str, frozenset] = {}
        self._by_word: Dict[str, Set[int]] = {}
        self._by_place_word: Dict[str, Set[int]] = {}
        for position, school in enumerate(self.schools):
            name = normalize_school_name(school.nama)
            # One shared copy of each word: "sd", "negeri", "1" repeat across
            # hundreds of thousands of names.
            words = tuple(sys.intern(word) for word in name.split())
            places = places_by_text.get(school.kab_kota)
            if places is None:
                places = places_by_text[school.kab_kota] = frozenset(place_words(school.kab_kota))
            self._names.append(name)
            self._name_words.append(words)
            self._place_words.append(places)
            for word in words:
                self._by_word.setdefault(word, set()).add(position)
            for word in places:
                self._by_place_word.setdefault(word, set()).add(position)
            pair = (school.kab_kota, school.provinsi)
            if pair not in resolved:
                region = resolve_kab_kota(school.kab_kota, resolve_provinsi(school.provinsi)) if school.kab_kota else None
                if region is None and school.kab_kota:
                    region = resolve_kab_kota(school.kab_kota)
                resolved[pair] = region.kode if region else None
            self._kode.append(resolved[pair])
            if resolved[pair]:
                self._by_kode.setdefault(resolved[pair], set()).add(position)
        self._vocabulary = sorted(self._by_word)
        self._place_vocabulary = sorted(self._by_place_word)
        # Built on the first search that needs typo tolerance.
        self._typo_names: Optional[_TypoIndex] = None
        self._typo_places: Optional[_TypoIndex] = None

    @classmethod
    def from_csv(cls, path, columns=None) -> "SchoolIndex":
        return cls(load_csv(path, columns))

    def __len__(self) -> int:
        return len(self.schools)

    # --- public API -------------------------------------------------------

    def search(
        self,
        query: str,
        limit: int = 20,
        kab_kota: Union[str, KabKota, Iterable, None] = None,
        provinsi: Union[str, Provinsi, None] = None,
    ) -> List[Match]:
        """Schools matching ``query``, best first. Empty for vague queries.

        A query needs at least one word beyond level, status and number:
        "SMAN 1" alone fits thousands of schools, so it returns nothing.
        With a ``kab_kota`` or ``provinsi`` filter it is no longer vague, so
        "SMAN 1" in Kota Malang is allowed (a sign-up form that asks for the
        kab/kota first, then the school).

        ``kab_kota`` takes a code ("35.78"), a name ("Kota Surabaya", "kab
        malang"), a KabKota, or a list of these. ``provinsi`` takes a code,
        name or alias ("jatim"). Schools whose kab_kota is missing or not in
        the official list are left out when either filter is used.
        """
        normalized = normalize_school_name(query)
        query_words = normalized.split()
        allowed = self._allowed(kab_kota, provinsi)
        if allowed is None:
            maybe_name = has_name_word(normalized) or (len(query_words) > 1 and query_words[-1] in LEVELS)
            if len(normalized) < 3 or not maybe_name:
                return []
        elif not query_words:
            return []
        words = self._expand_city_aliases(normalized.split())
        matches = self._collect(normalized, words, allow_typo=False, allowed=allowed)
        if not matches and any(permits_typo(word) for word in words):
            matches = self._collect(normalized, words, allow_typo=True, allowed=allowed)
        matches.sort(key=lambda item: (-item[1], self._names[item[0]], item[0]))
        return [Match(self.schools[position], rank) for position, rank in matches[:limit]]

    def best_match(
        self,
        query: str,
        kab_kota: Union[str, KabKota, Iterable, None] = None,
        provinsi: Union[str, Provinsi, None] = None,
    ) -> Optional[School]:
        """The one school ``query`` clearly means, else None.

        Clear means: it is the only result, or the only one with the same
        name. Use it to map free text (an old sign-up form, a spreadsheet
        column) to NPSN, and leave the None rows for a person to check.
        ``kab_kota`` and ``provinsi`` narrow it as in ``search``: "SMAN 3"
        with kab_kota="Kota Malang" is one school; without it, many.
        """
        results = self.search(query, limit=2, kab_kota=kab_kota, provinsi=provinsi)
        if len(results) == 1:
            return results[0].school
        if (
            len(results) == 2
            and results[0].rank == RANK_SAME_NAME
            and results[1].rank < RANK_SAME_NAME
        ):
            return results[0].school
        return None

    def kab_kota_of(self, school: School) -> Optional[KabKota]:
        """The official kab/kota for a school's kab_kota text, if it resolves.

        Use it to clean your table: "KAB. MALANG", "Kab Malang" and
        "Kabupaten Malang" all give 35.07 Kabupaten Malang.
        """
        position = self._position_by_npsn.get(school.npsn)
        if position is None:
            raise ValueError(f"NPSN {school.npsn} is not in this index")
        code = self._kode[position]
        return get_kab_kota(code) if code else None

    # --- matching ---------------------------------------------------------

    def _allowed(self, kab_kota, provinsi) -> Optional[Set[int]]:
        if kab_kota is None and provinsi is None:
            return None
        allowed: Optional[Set[int]] = None
        if kab_kota is not None:
            values = [kab_kota] if isinstance(kab_kota, (str, KabKota)) else list(kab_kota)
            allowed = set()
            for code in kab_kota_codes(values):
                allowed |= self._by_kode.get(code, set())
        if provinsi is not None:
            province = provinsi if isinstance(provinsi, Provinsi) else resolve_provinsi(provinsi)
            if province is None:
                raise ValueError(f"unknown provinsi: {provinsi!r}")
            in_province = set()
            for code, positions in self._by_kode.items():
                if code.startswith(province.kode + "."):
                    in_province |= positions
            allowed = in_province if allowed is None else allowed & in_province
        return allowed

    def _expand_city_aliases(self, words: List[str]) -> List[str]:
        expanded: List[str] = []
        for word in words:
            alias = self.city_aliases.get(word)
            if alias and word not in self._by_word and word not in self._by_place_word:
                expanded.extend(alias.split())
            else:
                expanded.append(word)
        return expanded

    def _candidates(self, word: str, prefix: bool, allow_typo: bool) -> Set[int]:
        found: Set[int] = set()
        for spelling in (word, *WORD_ALTERNATIVES.get(word, ())):
            found |= self._by_word.get(spelling, set())
        found |= self._by_place_word.get(word, set())
        if prefix:
            for candidate in _prefix_range(self._vocabulary, word):
                found |= self._by_word[candidate]
            for candidate in _prefix_range(self._place_vocabulary, word):
                found |= self._by_place_word[candidate]
        if allow_typo and permits_typo(word):
            if self._typo_names is None:
                # Places first: _typo_names is the "ready" flag, so a thread
                # that sees it set also sees _typo_places. Two threads may
                # both build it once; that is harmless.
                self._typo_places = _TypoIndex(self._by_place_word)
                self._typo_names = _TypoIndex(self._by_word)
            for candidate in self._typo_names.near(word):
                found |= self._by_word[candidate]
            for candidate in self._typo_places.near(word):
                found |= self._by_place_word[candidate]
        return found

    def _estimate(self, word: str, prefix: bool, allow_typo: bool) -> int:
        """Roughly how many schools ``word`` lets through. Used only for order."""
        size = sum(len(self._by_word.get(spelling, ())) for spelling in (word, *WORD_ALTERNATIVES.get(word, ())))
        size += len(self._by_place_word.get(word, ()))
        if prefix:
            names = _prefix_range(self._vocabulary, word)
            if len(names) <= 50:
                size += sum(len(self._by_word[v]) for v in names)
            else:
                size += len(self.schools)
            size += sum(len(self._by_place_word[v]) for v in _prefix_range(self._place_vocabulary, word))
        if allow_typo and permits_typo(word):
            size += 1000
        return size

    def _collect(self, normalized: str, words: List[str], allow_typo: bool, allowed: Optional[Set[int]] = None) -> list:
        """Candidates from the rarest words first, then check every word per school.

        Common words ("sd", "negeri") fit over 100k schools. Once the rarer
        words leave a short list, ``_rank`` checks the rest school by school,
        which is much cheaper than intersecting those big sets.
        """
        prefix = [_prefix_allowed(words, i) for i in range(len(words))]
        order = sorted(range(len(words)), key=lambda i: self._estimate(words[i], prefix[i], allow_typo))
        candidates: Optional[Set[int]] = allowed
        for index in order:
            if candidates is not None and len(candidates) <= SHORT_LIST:
                break
            pool = self._candidates(words[index], prefix[index], allow_typo)
            candidates = pool if candidates is None else candidates & pool
            if not candidates:
                return []
        matches = []
        for position in candidates or ():
            rank = self._rank(normalized, words, position, allow_typo)
            if rank is not None:
                matches.append((position, rank))
        return matches

    def _rank(self, normalized: str, words: List[str], position: int, allow_typo: bool) -> Optional[int]:
        """Check every word against one school; None if it does not match."""
        name_words = self._name_words[position]
        name_set = set(name_words)
        places = self._place_words[position]
        used_prefix = False
        typos = 0
        for index, word in enumerate(words):
            spellings = (word, *WORD_ALTERNATIVES.get(word, ()))
            if any(spelling in name_set for spelling in spellings) or word in places:
                continue
            if _prefix_allowed(words, index) and (
                any(candidate.startswith(word) for candidate in name_words)
                or any(place.startswith(word) for place in places)
            ):
                used_prefix = True
                continue
            if allow_typo and permits_typo(word) and (
                any(
                    candidate not in STRUCTURAL_WORDS
                    and candidate.isalpha()
                    and within_one_edit(word, candidate)
                    for candidate in name_words
                )
                or any(within_one_edit(word, place) for place in places)
            ):
                typos += 1
                if typos > 1:
                    return None
                continue
            return None
        if typos:
            return RANK_TYPO
        if used_prefix:
            return RANK_PREFIX
        if self._names[position] == normalized:
            return RANK_SAME_NAME
        return RANK_ALL_WORDS
