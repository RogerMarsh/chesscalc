# database_du.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Chess performance deferred update using Berkeley DB via tkinter."""

from solentware_base import db_tkinterdu_database
from solentware_base.core import _dbdu_tkinter

from ..shared import dbdu
from ..shared import alldu


class DbtkinterDatabaseduError(Exception):
    """Exception class for db_tkinter.database_du module."""


class Database(alldu.Alldu, dbdu.Dbdu, db_tkinterdu_database.Database):
    """Provide custom deferred update for chess performance database."""

    def __init__(self, DBfile, **kargs):
        """Delegate with DbtkinterDatabaseduError as exception class."""
        super().__init__(
            DBfile,
            DbtkinterDatabaseduError,
            ("-create", "-recover", "-txn", "-private", "-system_mem"),
            **kargs
        )


class DatabaseSU(Database):
    """Provide custom deferred update for chess performance database.

    Cursors can be created to access data which exists before deferred
    update starts.
    """

    def database_cursor(self, file, field, keyrange=None, recordset=None):
        """Override exception raised in _dbdu_tkinter.Database."""
        return super(_dbdu_tkinter.Database, self).database_cursor(
            file, field, keyrange=keyrange, recordset=recordset
        )
