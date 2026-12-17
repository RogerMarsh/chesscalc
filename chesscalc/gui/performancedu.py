# performancedu.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Define User Interface for deferred update process."""

import os
import datetime
import tkinter
import tkinter.font
import tkinter.messagebox
import queue
import multiprocessing
import multiprocessing.dummy

from solentware_misc.gui.logtextbase import LogTextBase

from solentware_bind.gui.bindings import Bindings

from solentware_base.core import constants as sb_core_constants

from .. import ERROR_LOG, APPLICATION_NAME, REPORT_DIRECTORY
from ..core import filespec
from ..shared import tabledu


class _Reporter:
    """Helper class to keep 'LogText' API for adding text to log.

    Not used in dptcompatdu module but is used in chessdptdu module.

    """

    def __init__(self, append_text, append_text_only, empty):
        """Note the timestamp plus text, and text only, append methods."""
        self.append_text = append_text
        self.append_text_only = append_text_only
        self.empty = empty


class DeferredUpdateProcess:
    """Define a process to do a deferred update task."""

    def __init__(
        self,
        database,
        method,
        du_class,
        report_queue,
        quit_event,
        increases,
        home_directory,
        pgn_directory,
        du_file,
    ):
        """Provide queues for communication with GUI."""
        self.database = database
        self.method = method
        self.du_class = du_class
        self.report_queue = report_queue
        self.quit_event = quit_event
        self.increases = increases
        self.home_directory = home_directory
        self.pgn_directory = pgn_directory
        self.du_file = du_file
        self.process = multiprocessing.Process(
            target=self._run_import,
            args=(),
        )

    def _report_to_log(self, text):
        """Add text to report queue with timestamp."""
        day, hms = (
            datetime.datetime.now().isoformat(timespec="seconds").split("T")
        )
        self.report_queue.put("".join((day, " ", hms, "  ", text, "\n")))

    def _report_to_log_text_only(self, text):
        """Add text to report queue without timestamp."""
        self.report_queue.put("".join(("                     ", text, "\n")))

    def _run_import(self):
        """Invoke method to do the deferred update and display job status."""
        self.method(
            self.home_directory,
            self.du_class,
            self.pgn_directory,
            file=self.du_file,
            reporter=_Reporter(
                self._report_to_log,
                self._report_to_log_text_only,
                self.report_queue.empty,
            ),
            quit_event=self.quit_event,
            increases=self.increases,
        )


class DeferredUpdate(Bindings):
    """Connect a chess performance database with UI for deferred update."""

    def __init__(
        self,
        deferred_update_module=None,
        database_class=None,
        home_directory=None,
        pgn_directory=None,
        sample=5000,
    ):
        """Create the database and User Interface objects.

        deferred_update_module - module with methods to do update tasks.
        database_class - access the database with an instance of this class.
        sample - estimate import size from first 'sample' games in PGN file.

        The deferred update module for each database engine will have one or
        more methods to do tasks as the target method of a multiprocessing
        Process: so these methods must have the same name in each module.

        """
        super().__init__()
        self.set_error_file_name(os.path.join(home_directory, ERROR_LOG))
        self.report_queue = multiprocessing.Queue()
        self.quit_event = multiprocessing.Event()
        self.increases = multiprocessing.Array("i", [0, 0, 0, 0])
        self.home_directory = home_directory
        self.pgn_directory = pgn_directory
        self.deferred_update_module = deferred_update_module
        self.sample = sample
        self._import_done = False
        self._import_job = None
        self._task_name = "estimating"  # Placeholder: no estimating done.
        self.database = database_class(
            home_directory,
            allowcreate=True,
            sysfolder=os.path.join(
                home_directory, sb_core_constants.DPT_SYSFUL_FOLDER
            ),
            deferupdatefiles={filespec.GAME_FILE_DEF},
        )

        self.root = tkinter.Tk()
        self.root.wm_title(
            " - ".join(
                (
                    " ".join((APPLICATION_NAME, "Import")),
                    os.path.basename(home_directory),
                )
            )
        )
        frame = tkinter.Frame(master=self.root)
        frame.pack(side=tkinter.BOTTOM)
        # Not yet sure 'self.buttonframe' should become 'buttonframe'.
        self.buttonframe = tkinter.Frame(master=frame)
        self.buttonframe.pack(side=tkinter.BOTTOM)
        tkinter.Button(
            master=self.buttonframe,
            text="Dismiss Log",
            underline=0,
            command=self.try_command(
                self._dismiss_import_log,
                self.buttonframe,
            ),
        ).pack(side=tkinter.RIGHT, padx=12)
        tkinter.Button(
            master=self.buttonframe,
            text="Stop Process",
            underline=0,
            command=self.try_command(self._stop_task, self.buttonframe),
        ).pack(side=tkinter.RIGHT, padx=12)
        tkinter.Button(
            master=self.buttonframe,
            text="Import",
            underline=0,
            command=self.try_command(self._do_import, self.buttonframe),
        ).pack(side=tkinter.RIGHT, padx=12)

        self.report = LogTextBase(
            master=self.root,
            cnf={"wrap": tkinter.WORD, "undo": tkinter.FALSE},
        )
        self.report.focus_set()
        self.bind(
            self.report,
            "<Alt-i>",
            function=self.try_event(self._do_import),
        )
        self.bind(
            self.report,
            "<Alt-d>",
            function=self.try_event(
                self._dismiss_import_log,
            ),
        )
        self.bind(
            self.report,
            "<Alt-s>",
            function=self.try_event(self._stop_task),
        )

        self.report.tag_configure(
            "margin",
            lmargin2=tkinter.font.nametofont(self.report.cget("font")).measure(
                "2010-05-23 10:20:57  "
            ),
        )
        self.tagstart = "1.0"
        self._report_to_log(
            "".join(("Ready to import to database ", home_directory, "."))
        )
        self.report.pack(
            side=tkinter.LEFT, fill=tkinter.BOTH, expand=tkinter.TRUE
        )
        self.root.iconify()
        self.root.update()
        self.root.deiconify()
        self._allow_task = True
        self._add_queued_reports_to_log()

    def _report_to_log(self, text):
        """Add text to report queue with timestamp."""
        day, hms = (
            datetime.datetime.now().isoformat(timespec="seconds").split("T")
        )
        self.report_queue.put("".join((day, " ", hms, "  ", text, "\n")))

    def _report_to_log_text_only(self, text):
        """Add text to report queue without timestamp."""
        self.report_queue.put("".join(("                     ", text, "\n")))

    def _add_queued_reports_to_log(self):
        """Check report queue every 200ms and add reports to log."""
        # Items are put on queue infrequently relative to polling, so testing
        # the unreliable qsize() value is worthwhile because it will usually
        # be 0 thus avoiding the Empty exception.
        while self.report_queue.qsize():
            try:
                self.report.append_raw_text(self.report_queue.get_nowait())
            except queue.Empty:
                pass
        self.root.after(200, self._add_queued_reports_to_log)

    def _deferred_update_stage_join(self):
        """join() deferred_update process then allow next stage."""
        self.du_task.process.join()
        self._allow_task = True

    def _deferred_update_import_join(self):
        """Delegate to _deferred_update_stage_join then copy players."""
        self._deferred_update_stage_join()
        self._import_done = True

        # Populate player file with player names from imported games.
        self._allow_task = False
        self._task_name = "copy players"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_players_deferred_update,
            self.deferred_update_module.DatabaseSU,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.PLAYER_FILE_DEF,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_copy_players_join
        )
        quit_thread.start()

    def _deferred_update_copy_players_join(self):
        """Delegate to _deferred_update_stage_join then copy events."""
        self._deferred_update_stage_join()

        # Populate player file with event names from imported games.
        self._allow_task = False
        self._task_name = "copy events"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_events_deferred_update,
            self.deferred_update_module.DatabaseSU,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.EVENT_FILE_DEF,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_copy_events_join
        )
        quit_thread.start()

    def _deferred_update_copy_events_join(self):
        """Delegate to _deferred_update_stage_join then copy time limits."""
        self._deferred_update_stage_join()

        # Populate player file with time limit names from imported games.
        self._allow_task = False
        self._task_name = "copy time limits"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_time_controls_deferred_update,
            self.deferred_update_module.DatabaseSU,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.TIME_FILE_DEF,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_copy_time_controls_join
        )
        quit_thread.start()

    def _deferred_update_copy_time_controls_join(self):
        """Delegate to _deferred_update_stage_join then copy terminations."""
        self._deferred_update_stage_join()

        # Populate player file with mode names from imported games.
        self._allow_task = False
        self._task_name = "copy terminations"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_terminations_deferred_update,
            self.deferred_update_module.DatabaseSU,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.TERMINATION_FILE_DEF,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_copy_terminations_join
        )
        quit_thread.start()

    def _deferred_update_copy_terminations_join(self):
        """Delegate to _deferred_update_stage_join then copy player types."""
        self._deferred_update_stage_join()

        # Populate player file with mode names from imported games.
        self._allow_task = False
        self._task_name = "copy player types"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_player_types_deferred_update,
            self.deferred_update_module.DatabaseSU,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.PLAYERTYPE_FILE_DEF,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_copy_player_types_join
        )
        quit_thread.start()

    def _deferred_update_copy_player_types_join(self):
        """Delegate to _deferred_update_stage_join then copy modes."""
        self._deferred_update_stage_join()

        # Populate player file with mode names from imported games.
        self._allow_task = False
        self._task_name = "copy modes"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_modes_deferred_update,
            self.deferred_update_module.DatabaseSU,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.MODE_FILE_DEF,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_copy_modes_join
        )
        quit_thread.start()

    def _deferred_update_copy_modes_join(self):
        """Delegate to _deferred_update_stage_join.

        Copy playing modes is final deferred update copy action.

        """
        self._deferred_update_stage_join()

    def _do_import(self, event=None):
        """Run import process if allowed and not already run.

        event is ignored and is present for compatibility between button click
        and keypress.

        """
        del event
        if not self._allow_task:
            tkinter.messagebox.showinfo(
                parent=self.root,
                title="Import",
                message="".join(
                    (
                        "Cannot start import because a task is in progress",
                        ".\n\nThe current task must be allowed to finish, ",
                        "or be stopped, before starting task.",
                    )
                ),
            )
            return
        if self._import_done:
            tkinter.messagebox.showinfo(
                parent=self.root,
                title="Import",
                message="".join(
                    (
                        "The import has been done.",
                        "\n\nDismiss Log and start again to repeat it or ",
                        "do another one.",
                    )
                ),
            )
            return
        if not tkinter.messagebox.askokcancel(
            parent=self.root,
            title="Import",
            message="".join(("Please confirm the import is to be started.",)),
        ):
            return

        # Import games from a directory tree containing PGN files.
        self._allow_task = False
        self._task_name = "import"
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            self.database,
            tabledu.do_deferred_update,
            self.deferred_update_module.Database,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            filespec.GAME_FILE_DEF,
        )
        self.du_task.process.start()
        self.quit_thread = multiprocessing.dummy.DummyProcess(
            target=self._deferred_update_import_join
        )
        self.quit_thread.start()

    def _stop_task(self, event=None):
        """Stop task.

        event is ignored and is present for compatibility between button click
        and keypress.

        """
        del event
        if self._allow_task:
            tkinter.messagebox.showinfo(
                parent=self.root,
                title="Stop",
                message="No task running to be stopped.",
            )
            return
        if not tkinter.messagebox.askokcancel(
            parent=self.root,
            title="Stop",
            message=self._task_name.join(
                ("Please confirm the ", " task is to be stopped.")
            ),
        ):
            return
        self.quit_event.set()

    def _dismiss_import_log(self, event=None):
        """Dismiss log display and quit process.

        event is ignored and is present for compatibility between button click
        and keypress.

        """
        del event
        if not self._allow_task:
            tkinter.messagebox.showinfo(
                parent=self.root,
                title="Dismiss",
                message="".join(
                    (
                        "Cannot dismiss because a task is in progress",
                        ".\n\nThe current task must be allowed to finish, ",
                        "or be stopped, before dismissing.",
                    )
                ),
            )
            return
        if tkinter.messagebox.askyesno(
            parent=self.root,
            title="Dismiss",
            message="".join(
                (
                    "Do you want to dismiss the import log?\n\n",
                    "The log will be saved in\n'ImportLog_<time stamp>'\n",
                    "on dismissal.",
                )
            ),
        ):
            directory = os.path.join(self.home_directory, REPORT_DIRECTORY)
            if not os.path.isdir(directory):
                tkinter.messagebox.showinfo(
                    parent=self.root,
                    title="Dismiss",
                    message="".join(
                        (
                            directory,
                            " is not a directory or does not exist\n\n",
                            "Please create this directory",
                        )
                    ),
                )
            while True:
                log_file = os.path.join(
                    directory,
                    "_".join(
                        (
                            "ImportLog",
                            datetime.datetime.now().isoformat(
                                sep="_", timespec="seconds"
                            ),
                        )
                    ),
                )
                if os.path.exists(log_file):
                    tkinter.messagebox.showinfo(
                        parent=self.root,
                        title="Dismiss",
                        message="".join(
                            (
                                os.path.basename(log_file),
                                " exists\n\nPlease try again",
                                " to get a new timestamp",
                            )
                        ),
                    )
                    continue
                with open(log_file, mode="w", encoding="utf-8") as logfile:
                    logfile.write(self.report.get("1.0", tkinter.END))
                break
            self.root.destroy()
