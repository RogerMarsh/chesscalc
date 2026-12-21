# registerrecord.py
# Copyright 2026 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Record definition classes for PGN tag value registers.

The register for each event, mode, player, playertype, termination,
timecontrol, and type, value encountered in all imported PGN files.

For database engines other than dpt-dbms there will be one file for games,
one file each for the PGN tag values indexing the games, and one register
file each for the PGN tag value files.

For dpt-dbms there may be several sets of game and PGN tag value files, but
only one register file for each set.  Depending on the composition of the
dpt-dbms groups the values in the register may not correspond to an entry
present in the current composition of the relevant group.  It is possible
an entry in a register corresponds to an entry in more than one file in the
relevant group.
"""

from solentware_base.core.record import KeyData
from solentware_base.core.record import ValueList
from solentware_base.core.record import Record
from solentware_base.core.segmentsize import SegmentSize

from . import filespec


class RegisterDBkey(KeyData):
    """Primary key of registered identity."""


class RegisterDBvalue(ValueList):
    """Registered identity data."""

    attributes = {}
    _attribute_order = ()
    assert set(_attribute_order) == set(attributes)

    def __init__(self):
        """Customise ValueList for registered identity data."""
        super().__init__()
        self.name = None
        self.name_field = None

    def empty(self):
        """(Re)Initialize value attribute."""
        self.name = None
        self.name_field = None

    def pack(self):
        """Generate register record and index data."""
        val = super().pack()
        index = val[1]
        index[self.name_field] = [self.name]
        return val


class RegisterDBrecord(Record):
    """Customise Record with RegisterDBkey and RegisterDBvalue by default."""

    def __init__(self, keyclass=RegisterDBkey, valueclass=RegisterDBvalue):
        """Delegate with keyclass and valueclass arguments."""
        super().__init__(keyclass, valueclass)

    def get_keys(self, datasource=None, partial=None):
        """Override, return [(key, value)] for datasource or []."""
        try:
            if partial is not None:
                return []
            srkey = datasource.dbhome.encode_record_number(self.key.pack())
            if datasource.primary:
                return [(srkey, self.srvalue)]
            dbname = datasource.dbname
            if dbname == self.value.name_field:
                return [(self.value.name, srkey)]
            return []
        except:  # pycodestyle E722: pylint is happy with following 'raise'.
            if datasource is None:
                return []
            raise


class _RegisterDBImporter(RegisterDBrecord):
    """Extend with methods to register names copied from game records.

    A code<name> table exists for each <name> table created from imported
    game records.  The code is sometimes used as a short version of the
    full name in
    """

    # Must be overridden in subclasses.
    file_def = None
    field_def = None
    code_file_def = None
    code_field_def = None
    reportname = None

    def create_tag_value_register_codes(
        self, database, reporter=None, quit_event=None, **kwargs
    ):
        """Return True if create tag value register codes file succeeds.

        quit_event allows the import to be interrupted by passing an Event
        instance which get queried after processing each tag value.
        kwargs soaks up arguments not used in this method.

        """
        del kwargs
        file_def = self.file_def
        field_def = self.field_def
        code_file_def = self.code_file_def
        code_field_def = self.code_field_def
        reportname = self.reportname
        if reporter is not None:
            reporter.append_text(reportname.join(("Register ", " names")))
        cursor = database.database_cursor(file_def, field_def)
        value = self.value
        value.name_field = code_field_def
        db_segment_size = SegmentSize.db_segment_size
        name_count = 0
        onfile_count = 0
        copy_count = 0
        prev_record = None
        record = cursor.first()
        while record:
            this_record = record[0]
            if prev_record == this_record:
                record = cursor.next()
                continue
            name_count += 1
            prev_record = this_record
            if quit_event and quit_event.is_set():
                if reporter is not None:
                    reporter.append_text_only("")
                    reporter.append_text("Copy stopped.")
                return False
            recordlist_key = database.recordlist_key(
                code_file_def,
                code_field_def,
                key=database.encode_record_selector(this_record),
            )
            if recordlist_key.count_records():
                recordlist_key.close()
                onfile_count += 1
                record = cursor.next()
                continue
            recordlist_key.close()
            copy_count += 1
            value.name = this_record
            self.key.recno = None
            self.put_record(database, code_file_def)
            if copy_count % db_segment_size == 0:
                # Need the cursor wrapping in berkeleydb, bsddb3, db_tkinter
                # and lmdb too.
                cursor.close()
                database.commit()
                database.deferred_update_housekeeping()
                database.start_transaction()
                cursor = database.database_cursor(file_def, field_def)
                cursor.setat(record)
                if reporter is not None:
                    reporter.append_text(
                        "".join(
                            (
                                reportname.title(),
                                " ",
                                value.name,
                                " is registered as ",
                                str(self.key.recno),
                            )
                        )
                    )
            record = cursor.next()
        if reporter is not None:
            reporter.append_text_only("")
            reporter.append_text(
                "".join(
                    (
                        str(copy_count),
                        " ",
                        reportname,
                        "s added to register.",
                    )
                )
            )
            reporter.append_text_only(
                "".join(
                    (
                        str(onfile_count),
                        " ",
                        reportname,
                        "s already registered.",
                    )
                )
            )
            reporter.append_text_only(
                "".join(
                    (
                        str(name_count),
                        " ",
                        reportname,
                        " references processed.",
                    )
                )
            )
            reporter.append_text_only("")
        return True


class EventRegisterDBImporter(_RegisterDBImporter):
    """Configure _RegisterDBImporter for Event table."""

    file_def = filespec.EVENT_FILE_DEF
    field_def = filespec.EVENT_IDENTITY_FIELD_DEF
    code_file_def = filespec.EVENT_CODE_FILE_DEF
    code_field_def = filespec.EVENT_NAME_FIELD_DEF
    reportname = filespec.EVENT_FILE_DEF


class PlayerRegisterDBImporter(_RegisterDBImporter):
    """Configure _RegisterDBImporter for Player table."""

    file_def = filespec.PLAYER_FILE_DEF
    field_def = filespec.PLAYER_IDENTITY_FIELD_DEF
    code_file_def = filespec.PLAYER_CODE_FILE_DEF
    code_field_def = filespec.PLAYER_NAME_FIELD_DEF
    reportname = filespec.PLAYER_FILE_DEF


class TimeRegisterDBImporter(_RegisterDBImporter):
    """Configure _RegisterDBImporter for Time Control table."""

    file_def = filespec.TIME_FILE_DEF
    field_def = filespec.TIME_IDENTITY_FIELD_DEF
    code_file_def = filespec.TIME_CODE_FILE_DEF
    code_field_def = filespec.TIME_NAME_FIELD_DEF
    reportname = "time control"


class ModeRegisterDBImporter(_RegisterDBImporter):
    """Configure _RegisterDBImporter for Playing Mode table."""

    file_def = filespec.MODE_FILE_DEF
    field_def = filespec.MODE_IDENTITY_FIELD_DEF
    code_file_def = filespec.MODE_CODE_FILE_DEF
    code_field_def = filespec.MODE_NAME_FIELD_DEF
    reportname = filespec.MODE_FILE_DEF


class TerminationRegisterDBImporter(_RegisterDBImporter):
    """Configure _RegisterDBImporter for Termination table."""

    file_def = filespec.TERMINATION_FILE_DEF
    field_def = filespec.TERMINATION_IDENTITY_FIELD_DEF
    code_file_def = filespec.TERMINATION_CODE_FILE_DEF
    code_field_def = filespec.TERMINATION_NAME_FIELD_DEF
    reportname = filespec.TERMINATION_FILE_DEF


class PlayerTypeRegisterDBImporter(_RegisterDBImporter):
    """Configure _RegisterDBImporter for Player Type table."""

    file_def = filespec.PLAYERTYPE_FILE_DEF
    field_def = filespec.PLAYERTYPE_IDENTITY_FIELD_DEF
    code_file_def = filespec.PLAYERTYPE_CODE_FILE_DEF
    code_field_def = filespec.PLAYERTYPE_NAME_FIELD_DEF
    reportname = "player type"
