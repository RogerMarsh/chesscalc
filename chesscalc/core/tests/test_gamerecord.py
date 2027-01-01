# test_gamerecord.py
# Licence: See LICENCE (BSD licence)

"""Unittests for chesscalc.core.gamerecord zero-length PGN tag handling."""

import os
import tempfile
import unittest

from chesscalc.core import constants
from chesscalc.core import delete_games
from chesscalc.core import filespec
from chesscalc.core import gamerecord
from chesscalc.shared import tabledu
from chesscalc.sqlite import database as sqlite_database
from chesscalc.sqlite import database_du as sqlite_database_du

try:
    from solentware_base.core import _lmdb as solentware_lmdb
    from chesscalc.lmdb import database as lmdb_database
    from chesscalc.lmdb import database_du as lmdb_database_du
except ImportError:
    solentware_lmdb = None
    lmdb_database = None
    lmdb_database_du = None


class _MemoryReporter:
    """Minimal reporter collecting lines written during deferred update."""

    def __init__(self):
        """Initialize line buffer."""
        self.lines = []

    def append_text(self, text):
        """Append timestamped line text."""
        self.lines.append(text)

    def append_text_only(self, text):
        """Append plain line text."""
        self.lines.append(text)

    @staticmethod
    def empty():
        """Report queue as empty."""
        return True


def _collect_index_keys(database, file_def, field_def):
    """Return all keys present in a database index in cursor order."""
    keys = []
    cursor = database.database_cursor(file_def, field_def)
    record = cursor.first()
    while record:
        keys.append(record[0])
        record = cursor.next()
    cursor.close()
    return keys


SAMPLE_PGN = """[Event "Test Event"]
[Site "London"]
[Date "2024.05.01"]
[Round "1"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1. e4 e5 1-0

[Event "Test Event"]
[Site "London"]
[Date "2024.05.02"]
[Round "2"]
[White "Alice"]
[Black "Charlie"]
[Result "1/2-1/2"]
[TimeControl ""]
[Mode ""]
[Termination ""]

1. d4 d5 1/2-1/2

[Event "Test Event"]
[Site "London"]
[Date "2024.05.03"]
[Round "3"]
[White "Bob"]
[Black "Charlie"]
[Result "0-1"]
[WhiteType ""]
[BlackType ""]

1. c4 c5 0-1

[Event "Test Event"]
[Site "London"]
[Date "2024.05.04"]
[Round "4"]
[White "Alice"]
[Black "Dave"]
[Result "1-0"]
[WhiteType "human"]
[BlackType ""]
[TimeControl "40/7200"]
[Mode "OTB"]
[Termination "normal"]

1. Nf3 Nf6 1-0

[Event "Test Event"]
[Site "London"]
[Date "2024.05.05"]
[Round "5"]
[White "Stockfish"]
[Black "Bob"]
[Result "1-0"]
[WhiteType "program"]
[BlackType ""]

1. e4 c5 1-0

[Event "Test Event"]
[Site "London"]
[Date "2024.05.06"]
[Round "6"]
[White "Alice"]
[Black "Eve"]
[Result "1-0"]
[Termination "bye"]
[TimeControl ""]

1-0
"""


class ZeroLengthTagValueTest(unittest.TestCase):
    """Verify zero-length optional PGN tag values are treated as absent."""

    def test_pack_detail_omits_zero_length_optional_tags(self):
        """Empty optional tag strings must not produce zero-length keys."""
        value = gamerecord.GameDBvalue()
        value.reference = {constants.FILE: "sample.pgn", constants.GAME: "1"}
        value.headers = {
            constants.TAG_EVENT: "Test Event",
            constants.TAG_SITE: "London",
            constants.TAG_DATE: "2024.05.01",
            constants.TAG_WHITE: "Alice",
            constants.TAG_BLACK: "Bob",
            constants.TAG_RESULT: "1-0",
            constants.TAG_TIMECONTROL: "",
            constants.TAG_MODE: "",
            constants.TAG_TERMINATION: "",
            constants.TAG_WHITETYPE: "",
            constants.TAG_BLACKTYPE: "",
        }
        index = {}
        value.pack_detail(index)

        self.assertEqual(index[filespec.GAME_TIMECONTROL_FIELD_DEF], [])
        self.assertEqual(index[filespec.GAME_MODE_FIELD_DEF], [])
        self.assertEqual(index[filespec.GAME_TERMINATION_FIELD_DEF], [])
        self.assertEqual(index[filespec.GAME_PLAYERTYPE_FIELD_DEF], [])

    def test_pack_detail_preserves_non_empty_optional_tags(self):
        """Non-empty optional tags (including '?' and '-') remain indexed."""
        value = gamerecord.GameDBvalue()
        value.reference = {constants.FILE: "sample.pgn", constants.GAME: "1"}
        value.headers = {
            constants.TAG_EVENT: "Test Event",
            constants.TAG_SITE: "London",
            constants.TAG_DATE: "2024.05.01",
            constants.TAG_WHITE: "Alice",
            constants.TAG_BLACK: "Bob",
            constants.TAG_RESULT: "1-0",
            constants.TAG_TIMECONTROL: "?",
            constants.TAG_MODE: "-",
            constants.TAG_TERMINATION: "normal",
            constants.TAG_WHITETYPE: "human",
            constants.TAG_BLACKTYPE: "",
        }
        index = {}
        value.pack_detail(index)

        self.assertEqual(index[filespec.GAME_TIMECONTROL_FIELD_DEF], ["?"])
        self.assertEqual(index[filespec.GAME_MODE_FIELD_DEF], ["-"])
        self.assertEqual(
            index[filespec.GAME_TERMINATION_FIELD_DEF], ["normal"]
        )
        self.assertEqual(index[filespec.GAME_PLAYERTYPE_FIELD_DEF], ["human"])

    def test_player_keys_match_between_empty_and_absent_playertype(self):
        """Empty BlackType/WhiteType produce the same keys as absent tags."""
        base_headers = {
            constants.TAG_EVENT: "Test Event",
            constants.TAG_WHITE: "Alice",
            constants.TAG_BLACK: "Bob",
        }
        absent = gamerecord.GameDBvalue()
        absent.headers = dict(base_headers)

        empty = gamerecord.GameDBvalue()
        empty.headers = dict(
            base_headers,
            **{
                constants.TAG_WHITETYPE: "",
                constants.TAG_BLACKTYPE: "",
            },
        )

        self.assertEqual(empty.white_key(), absent.white_key())
        self.assertEqual(empty.black_key(), absent.black_key())

    def test_get_keys_skips_empty_or_absent_timecontrol_and_mode(self):
        """get_keys returns [] instead of '' or KeyError for absent tags."""

        class _StubDbHome:
            @staticmethod
            def encode_record_number(value):
                return value

        class _StubDataSource:
            primary = False
            dbhome = _StubDbHome()

            def __init__(self, dbname):
                self.dbname = dbname

        record = gamerecord.GameDBrecord()
        record.key.recno = 1
        record.value.headers = {
            constants.TAG_TIMECONTROL: "",
            constants.TAG_MODE: "",
        }
        self.assertEqual(
            record.get_keys(
                _StubDataSource(filespec.GAME_TIMECONTROL_FIELD_DEF)
            ),
            [],
        )
        self.assertEqual(
            record.get_keys(_StubDataSource(filespec.GAME_MODE_FIELD_DEF)),
            [],
        )
        record.value.headers = {}
        self.assertEqual(
            record.get_keys(
                _StubDataSource(filespec.GAME_TIMECONTROL_FIELD_DEF)
            ),
            [],
        )
        self.assertEqual(
            record.get_keys(_StubDataSource(filespec.GAME_MODE_FIELD_DEF)),
            [],
        )

    def test_ratable_check_treats_empty_playertype_as_absent(self):
        """Empty WhiteType/BlackType are ratable; non-human and empty STR fail."""
        importer = gamerecord.GameDBImporter()
        base = {
            constants.TAG_EVENT: "Test Event",
            constants.TAG_SITE: "London",
            constants.TAG_DATE: "2024.05.01",
            constants.TAG_WHITE: "Alice",
            constants.TAG_BLACK: "Bob",
            constants.TAG_RESULT: "1-0",
        }

        importer.value.headers = dict(
            base,
            **{constants.TAG_WHITETYPE: "", constants.TAG_BLACKTYPE: ""},
        )
        self.assertFalse(importer._is_game_not_ratable_between_two_humans())

        importer.value.headers = dict(
            base, **{constants.TAG_WHITETYPE: "program"}
        )
        self.assertEqual(
            importer._is_game_not_ratable_between_two_humans(),
            "game is not between two human players",
        )

        importer.value.headers = dict(base, **{constants.TAG_WHITE: ""})
        self.assertIn(
            "White",
            importer._is_game_not_ratable_between_two_humans(),
        )

    def _run_full_import_and_assert(self, du_class, read_class):
        """Run full deferred update import and verify index/table contents."""
        with tempfile.TemporaryDirectory() as tmpdir:
            pgn_dir = os.path.join(tmpdir, "pgn")
            db_dir = os.path.join(tmpdir, "db")
            os.makedirs(pgn_dir)
            os.makedirs(db_dir)
            with open(
                os.path.join(pgn_dir, "sample.pgn"), "w", encoding="utf-8"
            ) as pgn_file:
                pgn_file.write(SAMPLE_PGN)

            init_db = read_class(db_dir)
            init_db.open_database()
            init_db.close_database()

            reporter = _MemoryReporter()
            tabledu.do_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.GAME_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_players_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.PLAYER_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_time_controls_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.TIME_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_modes_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.MODE_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_terminations_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.TERMINATION_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_player_types_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.PLAYERTYPE_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_register_time_controls_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.TIME_CODE_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_register_modes_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.MODE_CODE_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_register_terminations_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.TERMINATION_CODE_FILE_DEF,
                reporter=reporter,
            )
            tabledu.do_register_player_types_deferred_update(
                db_dir,
                du_class,
                pgn_dir,
                file=filespec.PLAYERTYPE_CODE_FILE_DEF,
                reporter=reporter,
            )

            cdb = read_class(db_dir)
            cdb.open_database()
            cdb.start_read_only_transaction()
            try:
                game_count = cdb.recordlist_ebm(
                    filespec.GAME_FILE_DEF
                ).count_records()
                self.assertEqual(game_count, 4)

                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.GAME_FILE_DEF,
                        filespec.GAME_TIMECONTROL_FIELD_DEF,
                    ),
                    ["40/7200"],
                )
                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.GAME_FILE_DEF,
                        filespec.GAME_MODE_FIELD_DEF,
                    ),
                    ["OTB"],
                )
                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.GAME_FILE_DEF,
                        filespec.GAME_TERMINATION_FIELD_DEF,
                    ),
                    ["normal"],
                )
                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.GAME_FILE_DEF,
                        filespec.GAME_PLAYERTYPE_FIELD_DEF,
                    ),
                    ["human"],
                )

                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.TIME_FILE_DEF,
                        filespec.TIME_ALIAS_FIELD_DEF,
                    ),
                    ["40/7200"],
                )
                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.MODE_FILE_DEF,
                        filespec.MODE_ALIAS_FIELD_DEF,
                    ),
                    ["OTB"],
                )
                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.TERMINATION_FILE_DEF,
                        filespec.TERMINATION_ALIAS_FIELD_DEF,
                    ),
                    ["normal"],
                )
                self.assertEqual(
                    _collect_index_keys(
                        cdb,
                        filespec.PLAYERTYPE_FILE_DEF,
                        filespec.PLAYERTYPE_ALIAS_FIELD_DEF,
                    ),
                    ["human"],
                )

                player_aliases = _collect_index_keys(
                    cdb,
                    filespec.PLAYER_FILE_DEF,
                    filespec.PLAYER_ALIAS_FIELD_DEF,
                )
                # Bob and Charlie in Game 3 ([WhiteType ""], [BlackType ""])
                # share the same None playertype identity as Games 1 & 2,
                # while Dave in Game 4 ([BlackType ""]) also gets None and
                # Alice in Game 4 ([WhiteType "human"]) gets 'human'.
                self.assertEqual(
                    player_aliases,
                    [
                        "('Alice', 'Test Event', None, None, None, None, None, 'human')",
                        "('Alice', 'Test Event', None, None, None, None, None, None)",
                        "('Bob', 'Test Event', None, None, None, None, None, None)",
                        "('Charlie', 'Test Event', None, None, None, None, None, None)",
                        "('Dave', 'Test Event', None, None, None, None, None, None)",
                    ],
                )
            finally:
                cdb.end_read_only_transaction()
                cdb.close_database()

            ignored_lines = [
                line
                for line in reporter.lines
                if 'with value "" ignored.' in line
            ]
            self.assertEqual(
                ignored_lines,
                [
                    'Game 2 in sample.pgn : tag TimeControl with value "" ignored.',
                    'Game 2 in sample.pgn : tag Mode with value "" ignored.',
                    'Game 2 in sample.pgn : tag Termination with value "" ignored.',
                    'Game 3 in sample.pgn : tag WhiteType with value "" ignored.',
                    'Game 3 in sample.pgn : tag BlackType with value "" ignored.',
                    'Game 4 in sample.pgn : tag BlackType with value "" ignored.',
                ],
            )
            # Games 5 and 6 were rejected and must not emit ignored-tag lines.
            self.assertFalse(
                any(
                    line.startswith(("Game 5 ", "Game 6 "))
                    and "ignored" in line
                    for line in reporter.lines
                )
            )

    def test_sqlite_deferred_update_ignores_zero_length_optional_tags(self):
        """SQLite3 import ignores empty optional tags consistently."""
        self._run_full_import_and_assert(
            sqlite_database_du.Database, sqlite_database.Database
        )

    def test_sqlite_reimport_and_delete_with_zero_length_tags(self):
        """Re-importing and deleting games with ignored '' tags succeeds."""
        with tempfile.TemporaryDirectory() as tmpdir:
            pgn_dir = os.path.join(tmpdir, "pgn")
            db_dir = os.path.join(tmpdir, "db")
            os.makedirs(pgn_dir)
            os.makedirs(db_dir)
            with open(
                os.path.join(pgn_dir, "sample.pgn"), "w", encoding="utf-8"
            ) as pgn_file:
                pgn_file.write(SAMPLE_PGN)

            init_db = sqlite_database.Database(db_dir)
            init_db.open_database()
            init_db.close_database()

            reporter = _MemoryReporter()
            tabledu.do_deferred_update(
                db_dir,
                sqlite_database_du.Database,
                pgn_dir,
                file=filespec.GAME_FILE_DEF,
                reporter=reporter,
            )
            # Re-importing the same file must not duplicate records or add ''.
            reimport_reporter = _MemoryReporter()
            tabledu.do_deferred_update(
                db_dir,
                sqlite_database_du.Database,
                pgn_dir,
                file=filespec.GAME_FILE_DEF,
                reporter=reimport_reporter,
            )

            cdb = sqlite_database.Database(db_dir)
            cdb.open_database()
            try:
                cdb.start_read_only_transaction()
                game_list = cdb.recordlist_ebm(filespec.GAME_FILE_DEF)
                self.assertEqual(game_list.count_records(), 4)
                cursor = game_list.create_recordsetbase_cursor()
                first_game = cursor.first()
                cursor.close()
                game_list.close()
                cdb.end_read_only_transaction()

                delete_reporter = _MemoryReporter()
                delete_games.delete_selected_file_or_bookmarked_games(
                    cdb,
                    [],
                    [(None, first_game[0])],
                    delete_reporter,
                    {},
                )

                cdb.start_read_only_transaction()
                remaining = cdb.recordlist_ebm(
                    filespec.GAME_FILE_DEF
                ).count_records()
                cdb.end_read_only_transaction()
                self.assertEqual(remaining, 0)
            finally:
                cdb.close_database()

    @unittest.skipIf(lmdb_database is None, "lmdb package not installed")
    def test_lmdb_deferred_update_ignores_zero_length_optional_tags(self):
        """LMDB import matches SQLite3 when optional tags have value ''."""
        try:
            self._run_full_import_and_assert(
                lmdb_database_du.Database, lmdb_database.Database
            )
        except solentware_lmdb.DatabaseError as exc:
            # solentware_base._lmdb expects English ENOENT text on first open.
            if "No such file or directory" not in str(exc):
                self.skipTest(f"lmdb locale error in solentware_base: {exc}")
            raise


if __name__ == "__main__":
    unittest.main()
