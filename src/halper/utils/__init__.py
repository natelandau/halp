"""Utility functions for halper."""

from .database import db_clear_table_data, db_tables_have_data, init_database
from .mankier import get_mankier_description, get_mankier_explanation
from .utilities import get_tldr_command, pluralize, strip_last_two_lines

__all__ = [
    "db_clear_table_data",
    "db_tables_have_data",
    "get_mankier_description",
    "get_mankier_explanation",
    "get_tldr_command",
    "init_database",
    "pluralize",
    "strip_last_two_lines",
]
