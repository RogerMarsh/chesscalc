# database_du.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Chess performance database deferred update using DPT via dpt."""

from solentware_base import dptdu_database

from ..shared import litedu
from ..shared import alldu


class DPTDatabaseduError(Exception):
    """Exception class for dpt.database_du module."""


class Database(alldu.Alldu, litedu.Litedu, dptdu_database.Database):
    """Provide custom deferred update for chess performance database."""

    # Probably enough for 100 million game import on Microsoft Windows 10 with
    # 8Gb memory running just ChessTab application.
    LOADMMFH_STR_FOR_PARMS = "".join(("LOADMMFH=", str(2000), " "))

    def __init__(self, databasefolder, **kargs):
        """Delegate with DPTDatabaseduError as exception class."""
        super().__init__(databasefolder, DPTDatabaseduError, **kargs)


# The module solentware_base.core._dptdu does not exist, or need to.
# The corresponding solentware_base.core._<name>du modules for the other
# database engines override the database_cursor() method definition to
# raise an exception.
# This module does not need to override the override and the DatabaseSU
# definition exists for compatibility.
# Perhaps chesscalc usage of database_cursor() implies the exception
# raising overrides should not exist.
DatabaseSU = Database
