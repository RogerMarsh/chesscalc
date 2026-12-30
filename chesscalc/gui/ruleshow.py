# ruleshow.py
# Copyright 2023 Roger Marsh
# Licence: See LICENCE (BSD licence)

"""Customize rule.Rule for insrtion of new rule into calculations list."""

import tkinter

from . import rule
from .eventspec import EventSpec


class RuleShow(rule.Rule):
    """Define widget to insert selection rule and calculated performances."""

    def _enable_entry_widgets(self):
        """Override to leave all entry widgets disenabled."""
        self._disable_entry_widgets()

    def insert_rule(self, update_widget_and_join_loop):
        """Insert selection rule into database."""
        if not tkinter.messagebox.askyesno(
            parent=self.frame,
            title=EventSpec.menu_selectors_show[1],
            message="Do you want to insert a copy of this rule?",
        ):
            return False
        return super().insert_rule(update_widget_and_join_loop)

    def update_rule(self):
        """Update selection rule on database."""
        tkinter.messagebox.showinfo(
            parent=self.frame,
            title=EventSpec.menu_selectors_show[1],
            message="Cannot update rule from Show",
        )

    def delete_rule(self):
        """Delete selection rule from database."""
        if not tkinter.messagebox.askyesno(
            parent=self.frame,
            title=EventSpec.menu_selectors_show[1],
            message="Do you want to delete this rule?",
        ):
            return False
        return super().delete_rule()
