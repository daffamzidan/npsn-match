"""Normalize and match Indonesian school names to NPSN."""

from .display import to_display_name
from .matcher import Match, SchoolIndex
from .normalize import normalize_school_name
from .regions import (
    KabKota,
    Provinsi,
    find_kab_kota,
    get_kab_kota,
    kab_kota_list,
    provinces,
    resolve_kab_kota,
    resolve_provinsi,
)
from .table import COLUMNS, School, TableError, load_csv, read_table

__all__ = [
    "COLUMNS",
    "KabKota",
    "Match",
    "Provinsi",
    "School",
    "SchoolIndex",
    "TableError",
    "find_kab_kota",
    "get_kab_kota",
    "kab_kota_list",
    "load_csv",
    "normalize_school_name",
    "provinces",
    "read_table",
    "resolve_kab_kota",
    "resolve_provinsi",
    "to_display_name",
]
__version__ = "0.2.0"
