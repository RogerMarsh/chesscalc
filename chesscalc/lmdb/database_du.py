# database_du.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Chess performance database deferred update using Symas LMDB via lmdb."""

from solentware_base import lmdbdu_database
from solentware_base.core import _lmdbdu

from ..shared import litedu
from ..shared import alldu


class LmdbDatabaseduError(Exception):
    """Exception class for lmdb.database_du module."""


class Database(alldu.Alldu, litedu.Litedu, lmdbdu_database.Database):
    """Provide custom deferred update for chess performance database."""

    # Tag value "" may be given for use as an index value.
    # Symas LMDB is known to not support zero length bytestring keys.
    zero_length_keys_supported = False

    def __init__(self, DBfile, **kargs):
        """Delegate with LmdbDatabaseduError as exception class."""
        super().__init__(DBfile, LmdbDatabaseduError, **kargs)

        # Assume DEFAULT_MAP_PAGES * 100 is enough for adding 64000 normal
        # sized games: the largest segment size holds 64000 games and a
        # commit is done after every segment.
        self._set_map_blocks_above_used_pages(100)

    def deferred_update_housekeeping(self):
        """Override to check map size and pages used expected page usage.

        The checks are done here because housekeeping happens when segments
        become full, a convenient point for commit and database resize.

        """
        self._set_map_size_above_used_pages_between_transactions(100)


class DatabaseSU(Database):
    """Provide custom deferred update for chess performance database.

    Cursors can be created to access data which exists before deferred
    update starts.
    """

    def database_cursor(self, file, field, keyrange=None, recordset=None):
        """Override exception raised in _lmdbdu.Database."""
        return super(_lmdbdu.Database, self).database_cursor(
            file, field, keyrange=keyrange, recordset=recordset
        )
