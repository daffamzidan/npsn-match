"""Normalize and match Indonesian school names to NPSN."""

from .display import to_display_name
from .matcher import Match, SchoolIndex
from .normalize import normalize_school_name
from .table import COLUMNS, School, TableError, load_csv, read_table

__all__ = [
    "COLUMNS",
    "Match",
    "School",
    "SchoolIndex",
    "TableError",
    "load_csv",
    "normalize_school_name",
    "read_table",
    "to_display_name",
]
__version__ = "0.1.0"
