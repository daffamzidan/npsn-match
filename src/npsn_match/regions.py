"""Official provinsi and kab/kota list, with codes, from the Kemendagri decree.

Source: Keputusan Menteri Dalam Negeri Nomor 300.2.2-2138 Tahun 2025
(Lampiran, section C). 38 provinsi, 514 kab/kota (416 kabupaten, 98 kota).
See data/SOURCE.md.

    >>> resolve_kab_kota("KAB. BANDUNG").kode
    '32.04'
    >>> [k.nama for k in find_kab_kota("bandung")]
    ['Kabupaten Bandung', 'Kota Bandung']
    >>> resolve_kab_kota("jakbar").nama
    'Kota Administrasi Jakarta Barat'
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Dict, Iterable, List, Optional, Tuple, Union

from .normalize import within_one_edit

CODE_PATTERN = re.compile(r"^\d{2}\.\d{2}$")
PROVINCE_CODE_PATTERN = re.compile(r"^\d{2}$")

# Leading words that say what kind of region it is, not which one.
KIND_WORDS = {"kota": "kota", "kab": "kabupaten", "kabupaten": "kabupaten"}
NOISE_WORDS = {"adm", "administrasi"}
PROVINCE_NOISE = {"prov", "provinsi", "propinsi"}
# Short forms used inside official names ("Kabupaten Kep. Siau ...").
WORD_EXPANSIONS = {"kep": "kepulauan"}

# Nicknames people use. Ours, not the decree's. Each maps to an official name.
KAB_KOTA_ALIASES = {
    "jakpus": "Kota Administrasi Jakarta Pusat",
    "jakut": "Kota Administrasi Jakarta Utara",
    "jakbar": "Kota Administrasi Jakarta Barat",
    "jaksel": "Kota Administrasi Jakarta Selatan",
    "jaktim": "Kota Administrasi Jakarta Timur",
    "pulau seribu": "Kabupaten Administrasi Kepulauan Seribu",
    "jogja": "Kota Yogyakarta",
    "jogjakarta": "Kota Yogyakarta",
    "yogya": "Kota Yogyakarta",
    "jogya": "Kota Yogyakarta",
    "solo": "Kota Surakarta",
    "tangsel": "Kota Tangerang Selatan",
    "sitaro": "Kabupaten Kep. Siau Tagulandang Biaro",
}
PROVINCE_ALIASES = {
    "nad": "Aceh",
    "nanggroe aceh darussalam": "Aceh",
    "sumut": "Sumatera Utara",
    "sumbar": "Sumatera Barat",
    "sumsel": "Sumatera Selatan",
    "babel": "Kepulauan Bangka Belitung",
    "bangka belitung": "Kepulauan Bangka Belitung",
    "kepri": "Kepulauan Riau",
    "dki": "Daerah Khusus Ibukota Jakarta",
    "dki jakarta": "Daerah Khusus Ibukota Jakarta",
    "dkj": "Daerah Khusus Ibukota Jakarta",
    "daerah khusus jakarta": "Daerah Khusus Ibukota Jakarta",
    "jakarta": "Daerah Khusus Ibukota Jakarta",
    "jabar": "Jawa Barat",
    "jateng": "Jawa Tengah",
    "diy": "Daerah Istimewa Yogyakarta",
    "di yogyakarta": "Daerah Istimewa Yogyakarta",
    "yogyakarta": "Daerah Istimewa Yogyakarta",
    "jogja": "Daerah Istimewa Yogyakarta",
    "jatim": "Jawa Timur",
    "ntb": "Nusa Tenggara Barat",
    "ntt": "Nusa Tenggara Timur",
    "kalbar": "Kalimantan Barat",
    "kalteng": "Kalimantan Tengah",
    "kalsel": "Kalimantan Selatan",
    "kaltim": "Kalimantan Timur",
    "kaltara": "Kalimantan Utara",
    "sulut": "Sulawesi Utara",
    "sulteng": "Sulawesi Tengah",
    "sulsel": "Sulawesi Selatan",
    "sultra": "Sulawesi Tenggara",
    "sulbar": "Sulawesi Barat",
    "malut": "Maluku Utara",
    "pbd": "Papua Barat Daya",
}


@dataclass(frozen=True)
class Provinsi:
    kode: str
    nama: str


@dataclass(frozen=True)
class KabKota:
    kode: str
    jenis: str  # "kabupaten" or "kota"
    nama: str  # official name, e.g. "Kota Administrasi Jakarta Barat"
    provinsi: Provinsi

    @property
    def short_name(self) -> str:
        """The name without its kind: "Jakarta Barat", "Bandung"."""
        return " ".join(w.capitalize() if w == w.lower() else w for w in _parse(self.nama)[1].split())


def _tokens(text: str) -> List[str]:
    words = re.findall(r"[^\W_]+", text.lower())
    return [WORD_EXPANSIONS.get(word, word) for word in words]


def _parse(text: str) -> Tuple[Optional[str], str]:
    """("kabupaten", "bandung barat") for "KAB. BANDUNG BARAT"."""
    words = _tokens(text)
    kind = None
    while words and (words[0] in KIND_WORDS or words[0] in NOISE_WORDS):
        kind = KIND_WORDS.get(words[0], kind)
        words.pop(0)
    return kind, " ".join(words)


def _key(core: str) -> str:
    # "Fak Fak" = "Fakfak", "Toli-Toli" = "Tolitoli", "Bau Bau" = "Baubau".
    return core.replace(" ", "")


class _Regions:
    def __init__(self):
        data = resources.files(__package__).joinpath("data")
        with data.joinpath("provinsi.csv").open(encoding="utf-8") as handle:
            self.provinces = [Provinsi(row["kode"], row["nama"]) for row in csv.DictReader(handle)]
        by_code = {p.kode: p for p in self.provinces}
        with data.joinpath("kab_kota.csv").open(encoding="utf-8") as handle:
            self.kab_kota = [
                KabKota(row["kode"], row["jenis"], row["nama"], by_code[row["kode_provinsi"]])
                for row in csv.DictReader(handle)
            ]
        self.province_by_code = by_code
        self.kab_kota_by_code = {k.kode: k for k in self.kab_kota}
        self.kab_kota_by_key: Dict[str, List[KabKota]] = {}
        for item in self.kab_kota:
            self.kab_kota_by_key.setdefault(_key(_parse(item.nama)[1]), []).append(item)
        by_name = {item.nama: item for item in self.kab_kota}
        self.kab_kota_aliases = {
            _key(" ".join(_tokens(alias))): by_name[name] for alias, name in KAB_KOTA_ALIASES.items()
        }
        self.province_by_key: Dict[str, Provinsi] = {_key(" ".join(_tokens(p.nama))): p for p in self.provinces}
        province_by_name = {p.nama: p for p in self.provinces}
        for alias, name in PROVINCE_ALIASES.items():
            self.province_by_key.setdefault(_key(" ".join(_tokens(alias))), province_by_name[name])


@lru_cache(maxsize=1)
def _regions() -> _Regions:
    return _Regions()


# --- provinsi ---------------------------------------------------------------


def provinces() -> List[Provinsi]:
    """All 38 provinsi, in code order."""
    return list(_regions().provinces)


def resolve_provinsi(text: str) -> Optional[Provinsi]:
    """"Prov. Jawa Barat", "jabar", "32" -> Jawa Barat; None if unknown."""
    text = (text or "").strip()
    regions = _regions()
    if PROVINCE_CODE_PATTERN.match(text):
        return regions.province_by_code.get(text)
    words = [w for w in _tokens(text) if w not in PROVINCE_NOISE]
    return regions.province_by_key.get(_key(" ".join(words)))


# --- kab/kota ---------------------------------------------------------------


def kab_kota_list(provinsi: Union[str, Provinsi, None] = None) -> List[KabKota]:
    """All kab/kota, or those of one provinsi (code, name or alias). For dropdowns."""
    items = _regions().kab_kota
    if provinsi is None:
        return list(items)
    province = provinsi if isinstance(provinsi, Provinsi) else resolve_provinsi(provinsi)
    if province is None:
        raise ValueError(f"unknown provinsi: {provinsi!r}")
    return [item for item in items if item.provinsi == province]


def get_kab_kota(kode: str) -> Optional[KabKota]:
    """Look up by code: "35.78" -> Kota Surabaya."""
    return _regions().kab_kota_by_code.get(kode)


def find_kab_kota(
    text: str,
    provinsi: Union[str, Provinsi, None] = None,
    allow_typo: bool = True,
) -> List[KabKota]:
    """Every kab/kota ``text`` can mean, in code order.

    "Bandung" is both a kabupaten and a kota, so it returns both. Write
    "Kota Bandung" or "Kab. Bandung", or pass ``provinsi``, to narrow it.
    When nothing matches exactly, a name one typo away counts
    ("Surbaya" -> Kota Surabaya) unless ``allow_typo`` is False.
    """
    text = (text or "").strip()
    if not text:
        return []
    regions = _regions()
    if CODE_PATTERN.match(text):
        found = regions.kab_kota_by_code.get(text)
        return [found] if found else []
    kind, core = _parse(text)
    key = _key(core)
    alias = regions.kab_kota_aliases.get(key)
    candidates = [alias] if alias else regions.kab_kota_by_key.get(key, [])
    if not candidates and allow_typo and len(key) >= 5:
        # One typo: "Surbaya" -> Surabaya. Only names of 5+ letters.
        candidates = [
            item
            for other, items in regions.kab_kota_by_key.items()
            if within_one_edit(key, other)
            for item in items
        ]
    if kind:
        candidates = [item for item in candidates if item.jenis == kind]
    if provinsi is not None:
        province = provinsi if isinstance(provinsi, Provinsi) else resolve_provinsi(provinsi)
        candidates = [item for item in candidates if item.provinsi == province]
    return sorted(candidates, key=lambda item: item.kode)


def resolve_kab_kota(
    text: str,
    provinsi: Union[str, Provinsi, None] = None,
    allow_typo: bool = True,
) -> Optional[KabKota]:
    """The one kab/kota ``text`` means, or None if unknown or ambiguous."""
    found = find_kab_kota(text, provinsi, allow_typo)
    return found[0] if len(found) == 1 else None


def kab_kota_codes(values: Iterable[Union[str, KabKota]]) -> set:
    """Codes for a mix of codes, names and KabKota objects. Raises on unknown names."""
    codes = set()
    for value in values:
        if isinstance(value, KabKota):
            codes.add(value.kode)
            continue
        found = find_kab_kota(value)
        if not found:
            raise ValueError(f"unknown kab/kota: {value!r}")
        codes.update(item.kode for item in found)
    return codes


def query_aliases() -> Dict[str, str]:
    """{"jakbar": "jakarta barat", ...}: nicknames as the words of the real name."""
    return {
        alias: " ".join(_tokens(_parse(name)[1]))
        for alias, name in KAB_KOTA_ALIASES.items()
        if " " not in alias
    }
