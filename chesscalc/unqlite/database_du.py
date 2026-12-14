# database_du.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Chess performance database deferred update using Unqlite via unqlite."""

from solentware_base import unqlitedu_database
from solentware_base.core import _nosqldu

from ..shared import litedu
from ..shared import alldu


class UnqliteDatabaseduError(Exception):
    """Exception class for unqlite.database_du module."""


class Database(alldu.Alldu, litedu.Litedu, unqlitedu_database.Database):
    """Provide custom deferred update for chess performance database."""

    def __init__(self, unqlitefile, **kargs):
        """Delegate with UnqliteDatabaseduError as exception class."""
        super().__init__(unqlitefile, UnqliteDatabaseduError, **kargs)


class DatabaseSU(Database):
    """Provide custom deferred update for chess performance database.

    Cursors can be created to access data which exists before deferred
    update starts.
    """

    def database_cursor(self, file, field, keyrange=None, recordset=None):
        """Override exception raised in _nosqldu.Database."""
        return super(_nosqldu.Database, self).database_cursor(
            file, field, keyrange=keyrange, recordset=recordset
        )
