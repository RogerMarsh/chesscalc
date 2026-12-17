# identityrecord.py
# Copyright 2026 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Record definition classes for PGN tag value codes.

The identity attribute for each event, mode, player, playertype,
termination. timecontrol, and type, record is given a unique indentifier,
"""

from solentware_base.core.record import KeyData
from solentware_base.core.record import ValueList
from solentware_base.core.record import Record
from solentware_base.core.segmentsize import SegmentSize

from . import filespec


class IdentityDBkey(KeyData):
    """Primary key of identity."""


class IdentityDBvalue(ValueList):
    """Identity data."""

    attributes = {}
    _attribute_order = ()
    assert set(_attribute_order) == set(attributes)

    def __init__(self):
        """Customise ValueList for identity data."""
        super().__init__()
        self.name = None
        self.code = None

    def empty(self):
        """(Re)Initialize value attribute."""
        self.name = None
        self.code = None

    def pack(self):
        """Generate identity record and index data."""
        val = super().pack()
        index = val[1]
        index[filespec.NAME_FIELD_DEF] = [self.name]
        return val


class IdentityDBrecord(Record):
    """Customise Record with IdentityDBkey and IdentityDBvalue by default."""

    def __init__(self, keyclass=IdentityDBkey, valueclass=IdentityDBvalue):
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
            if dbname == filespec.NAME_FIELD_DEF:
                return [(self.value.name, srkey)]
            return []
        except:  # pycodestyle E722: pylint is happy with following 'raise'.
            if datasource is None:
                return []
            raise


class _IdentityDBImporter(IdentityDBrecord):
    """Extend with methods to register names copied from game records.

    A code<name> table exists for each <name> table created from imported
    game records.  The code is sometimes used as a short version of the
    full name in
    """

    # Must be overridden in subclasses.
    file_def = None
    field_def = None
    code_file_def = None
    reportname = None

    def create_tag_value_identity_codes(
        self, database, reporter=None, quit_event=None, **kwargs
    ):
        """Return True if create tag value identity codes file succeeds.

        quit_event allows the import to be interrupted by passing an Event
        instance which get queried after processing each tag value.
        kwargs soaks up arguments not used in this method.

        """
        del kwargs
        file_def = self.file_def
        field_def = self.field_def
        code_file_def = self.code_file_def
        reportname = self.reportname
        if reporter is not None:
            reporter.append_text(reportname.join(("Register ", " names")))
        cursor = database.database_cursor(file_def, field_def)
        value = self.value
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
                file_def,
                field_def,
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
                                reportname.title,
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


class EventIdentityDBImporter(_IdentityDBImporter):
    """Configure _IdentityDBImporter for Event table."""

    file_def = filespec.EVENT_FILE_DEF
    field_def = filespec.EVENT_FIELD_DEF
    code_file_def = filespec.EVENT_CODE_FILE_DEF
    reportname = filespec.EVENT_FILE_DEF


class PlayerIdentityDBImporter(_IdentityDBImporter):
    """Configure _IdentityDBImporter for Player table."""

    file_def = filespec.PLAYER_FILE_DEF
    field_def = filespec.PLAYER_FIELD_DEF
    code_file_def = filespec.PLAYER_CODE_FILE_DEF
    reportname = filespec.PLAYER_FILE_DEF


class TimeIdentityDBImporter(_IdentityDBImporter):
    """Configure _IdentityDBImporter for Time Control table."""

    file_def = filespec.TIME_FILE_DEF
    field_def = filespec.TIME_FIELD_DEF
    code_file_def = filespec.TIME_CODE_FILE_DEF
    reportname = "time control"


class ModeIdentityDBImporter(_IdentityDBImporter):
    """Configure _IdentityDBImporter for Playing Mode table."""

    file_def = filespec.MODE_FILE_DEF
    field_def = filespec.MODE_FIELD_DEF
    code_file_def = filespec.MODE_CODE_FILE_DEF
    reportname = filespec.MODE_FILE_DEF


class TerminationIdentityDBImporter(_IdentityDBImporter):
    """Configure _IdentityDBImporter for Termination table."""

    file_def = filespec.TERMINATION_FILE_DEF
    field_def = filespec.TERMINATION_IDENTITY_FIELD_DEF
    code_file_def = filespec.TERMINATION_CODE_FILE_DEF
    reportname = filespec.TERMINATION_FILE_DEF


class PlayerTypeIdentityDBImporter(_IdentityDBImporter):
    """Configure _IdentityDBImporter for Player Type table."""

    file_def = filespec.PLAYERTYPE_FILE_DEF
    field_def = filespec.PLAYERTYPE_FIELD_DEF
    code_file_def = filespec.PLAYERTYPE_CODE_FILE_DEF
    reportname = "player type"
