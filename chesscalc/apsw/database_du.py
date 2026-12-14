# database_du.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Chess performance database deferred update using Sqlite 3 via apsw."""

from solentware_base import apswdu_database
from solentware_base.core import _sqlitedu

from ..shared import litedu
from ..shared import alldu


class ApswDatabaseduError(Exception):
    """Exception class for apsw.database_du module."""


class Database(alldu.Alldu, litedu.Litedu, apswdu_database.Database):
    """Provide custom deferred update for chess performance database."""

    def __init__(self, sqlite3file, **kargs):
        """Delegate with ApswDatabaseduError as exception class."""
        super().__init__(sqlite3file, ApswDatabaseduError, **kargs)


class DatabaseSU(Database):
    """Provide custom deferred update for chess performance database.

    Cursors can be created to access data which exists before deferred
    update starts.
    """

    def database_cursor(self, file, field, keyrange=None, recordset=None):
        """Override exception raised in _sqlitedu.Database."""
        return super(_sqlitedu.Database, self).database_cursor(
            file, field, keyrange=keyrange, recordset=recordset
        )
