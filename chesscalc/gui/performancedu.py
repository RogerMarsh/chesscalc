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

    def _deferred_update_stage_start(self, name, method, file, join_method):
        """Start process to update file by method and wait in join_method.

        name is available for reports about the task.

        join_method will start the next stage after join on the process
        running method.

        """
        self._allow_task = False
        self._task_name = name
        self.quit_event.clear()
        self.du_task = DeferredUpdateProcess(
            method,
            self.deferred_update_module.Database,
            self.report_queue,
            self.quit_event,
            self.increases,
            self.home_directory,
            self.pgn_directory,
            file,
        )
        self.du_task.process.start()
        quit_thread = multiprocessing.dummy.DummyProcess(target=join_method)
        quit_thread.start()

    def _join_import_then_start_copy_players(self):
        """Delegate to _deferred_update_stage_join then copy players."""
        self._deferred_update_stage_join()
        self._import_done = True
        self._deferred_update_stage_start(
            "copy players",
            tabledu.do_players_deferred_update,
            filespec.PLAYER_FILE_DEF,
            self._join_copy_players_then_start_copy_events,
        )

    def _join_copy_players_then_start_copy_events(self):
        """Delegate to _deferred_update_stage_join then copy events."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "copy events",
            tabledu.do_events_deferred_update,
            filespec.EVENT_FILE_DEF,
            self._join_copy_events_then_start_copy_time_controls,
        )

    def _join_copy_events_then_start_copy_time_controls(self):
        """Delegate to _deferred_update_stage_join then copy time limits."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "copy time limits",
            tabledu.do_time_controls_deferred_update,
            filespec.EVENT_FILE_DEF,
            self._join_copy_time_controls_then_start_copy_terminations,
        )

    def _join_copy_time_controls_then_start_copy_terminations(self):
        """Delegate to _deferred_update_stage_join then copy terminations."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "copy terminations",
            tabledu.do_terminations_deferred_update,
            filespec.TERMINATION_FILE_DEF,
            self._join_copy_terminations_then_start_copy_player_types,
        )

    def _join_copy_terminations_then_start_copy_player_types(self):
        """Delegate to _deferred_update_stage_join then copy player types."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "copy player types",
            tabledu.do_player_types_deferred_update,
            filespec.PLAYERTYPE_FILE_DEF,
            self._join_copy_player_types_then_start_copy_modes,
        )

    def _join_copy_player_types_then_start_copy_modes(self):
        """Delegate to _deferred_update_stage_join then copy modes."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "copy modes",
            tabledu.do_modes_deferred_update,
            filespec.MODE_FILE_DEF,
            self._join_copy_modes_then_start_register_players,
        )

    def _join_copy_modes_then_start_register_players(self):
        """Delegate to _deferred_update_stage_join then register players."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "register players",
            tabledu.do_register_players_deferred_update,
            filespec.PLAYER_CODE_FILE_DEF,
            self._join_register_players_then_start_register_events,
        )

    def _join_register_players_then_start_register_events(self):
        """Delegate to _deferred_update_stage_join then register events."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "register events",
            tabledu.do_register_events_deferred_update,
            filespec.EVENT_CODE_FILE_DEF,
            self._join_register_events_then_start_register_time_controls,
        )

    def _join_register_events_then_start_register_time_controls(self):
        """Delegate to _deferred_update_stage_join then register times."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "register time limits",
            tabledu.do_register_time_controls_deferred_update,
            filespec.TIME_CODE_FILE_DEF,
            self._join_register_time_controls_then_start_register_terminations,
        )

    def _join_register_time_controls_then_start_register_terminations(self):
        """Delegate _deferred_update_stage_join then register terminations."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "register terminations",
            tabledu.do_register_terminations_deferred_update,
            filespec.TERMINATION_CODE_FILE_DEF,
            self._join_register_terminations_then_start_register_player_types,
        )

    def _join_register_terminations_then_start_register_player_types(self):
        """Delegate to _deferred_update_stage_join then register types."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "register player types",
            tabledu.do_register_player_types_deferred_update,
            filespec.PLAYERTYPE_CODE_FILE_DEF,
            self._join_register_player_types_then_start_register_modes,
        )

    def _join_register_player_types_then_start_register_modes(self):
        """Delegate to _deferred_update_stage_join then register modes."""
        self._deferred_update_stage_join()
        self._deferred_update_stage_start(
            "register modes",
            tabledu.do_register_modes_deferred_update,
            filespec.MODE_CODE_FILE_DEF,
            self._join_register_modes,
        )

    def _join_register_modes(self):
        """Delegate to _deferred_update_stage_join.

        Register playing modes is final deferred update copy and register
        action.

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
        self._deferred_update_stage_start(
            "import",
            tabledu.do_deferred_update,
            filespec.GAME_FILE_DEF,
            self._join_import_then_start_copy_players,
        )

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
