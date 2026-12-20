"""The standard school table and a CSV loader for it.

One row per school, with these columns:

    npsn, nama, bentuk, status, kecamatan, kab_kota, provinsi

Only ``npsn`` and ``nama`` are required. ``kab_kota`` is what lets a query
like "sma kenari 3 surabaya" find a school whose name leaves the city out.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional, Union

from .display import to_display_name

COLUMNS = ("npsn", "nama", "bentuk", "status", "kecamatan", "kab_kota", "provinsi")
REQUIRED = ("npsn", "nama")

# NPSN is 8 characters. Most are digits; a few official ones start with a letter.
NPSN_PATTERN = re.compile(r"^[A-Z0-9]{8}$")


@dataclass(frozen=True)
class School:
    npsn: str
    nama: str
    bentuk: str = ""
    status: str = ""
    kecamatan: str = ""
    kab_kota: str = ""
    provinsi: str = ""

    @property
    def display_name(self) -> str:
        """"SMAS KRISTEN KENARI 3" -> "SMA Kristen Kenari 3"."""
        return to_display_name(self.nama)


@dataclass(frozen=True)
class Problem:
    line: int
    message: str
    # Fatal rows are skipped. A duplicate NPSN is not fatal: the first row is kept.
    fatal: bool = True

    def __str__(self) -> str:
        return f"line {self.line}: {self.message}"


@dataclass
class Table:
    schools: list = field(default_factory=list)
    problems: list = field(default_factory=list)


class TableError(ValueError):
    def __init__(self, problems: list):
        self.problems = problems
        shown = "\n".join(f"  {p}" for p in problems[:20])
        more = f"\n  ... and {len(problems) - 20} more" if len(problems) > 20 else ""
        super().__init__(f"{len(problems)} problem(s) in the school table:\n{shown}{more}")


PathLike = Union[str, Path]


def read_table(
    path: PathLike,
    columns: Optional[Mapping[str, str]] = None,
    check_regions: bool = True,
) -> Table:
    """Read a CSV into schools, collecting problems instead of stopping.

    ``columns`` maps standard names to the names in your file, for example
    ``{"nama": "nama_sekolah", "kab_kota": "kabupaten"}``. Comma, semicolon
    and tab separated files are all accepted.

    With ``check_regions`` (the default), a kab_kota that is not in the
    official Kemendagri list, or that could mean two places ("Bandung"), is
    reported as a warning. The row is still loaded.
    """
    names = {column: column for column in COLUMNS}
    names.update(columns or {})
    table = Table()
    seen: dict = {}
    region_cache: dict = {}
    with open(path, newline="", encoding="utf-8-sig") as handle:
        sample = handle.read(64 * 1024)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample.splitlines()[0] if sample else "", ",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(handle, dialect=dialect)
        header = [h.strip() for h in (reader.fieldnames or [])]
        reader.fieldnames = header
        missing = [names[c] for c in REQUIRED if names[c] not in header]
        if missing:
            raise TableError([Problem(1, f"missing column(s): {', '.join(missing)}")])
        for row in reader:
            line = reader.line_num
            values = {
                column: (row.get(names[column]) or "").strip() for column in COLUMNS
            }
            values["npsn"] = values["npsn"].upper()
            if not values["nama"]:
                table.problems.append(Problem(line, "empty nama"))
                continue
            if not NPSN_PATTERN.match(values["npsn"]):
                table.problems.append(
                    Problem(line, f"NPSN {values['npsn']!r} is not 8 letters or digits")
                )
                continue
            if values["npsn"] in seen:
                table.problems.append(
                    Problem(
                        line,
                        f"NPSN {values['npsn']} already on line {seen[values['npsn']]}; kept the first",
                        fatal=False,
                    )
                )
                continue
            seen[values["npsn"]] = line
            table.schools.append(School(**values))
            if check_regions and values["kab_kota"]:
                warning = _region_warning(values["kab_kota"], values["provinsi"], region_cache)
                if warning:
                    table.problems.append(Problem(line, warning, fatal=False))
    return table


def _region_warning(kab_kota: str, provinsi: str, cache: dict) -> Optional[str]:
    from .regions import find_kab_kota, resolve_provinsi

    pair = (kab_kota, provinsi)
    if pair in cache:
        return cache[pair]
    province = resolve_provinsi(provinsi) if provinsi else None
    exact = (find_kab_kota(kab_kota, province, allow_typo=False) if province else []) or find_kab_kota(
        kab_kota, allow_typo=False
    )
    if len(exact) == 1:
        warning = None
    elif len(exact) > 1:
        names = ", ".join(item.nama for item in exact)
        warning = f"kab_kota {kab_kota!r} could mean {names}; write the full name"
    else:
        guess = find_kab_kota(kab_kota, province) or find_kab_kota(kab_kota)
        if len(guess) == 1:
            warning = f"kab_kota {kab_kota!r} is not in the Kemendagri list; did you mean {guess[0].nama}?"
        else:
            warning = f"kab_kota {kab_kota!r} is not in the Kemendagri list"
    cache[pair] = warning
    return warning


def load_csv(path: PathLike, columns: Optional[Mapping[str, str]] = None) -> list:
    """Read a CSV into schools. Raises TableError if any row is unusable."""
    table = read_table(path, columns)
    fatal = [p for p in table.problems if p.fatal]
    if fatal:
        raise TableError(fatal)
    return table.schools
