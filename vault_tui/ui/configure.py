"""Startup configuration UI (curses)."""

from __future__ import annotations

import json
import sys
import curses

from vault_tui.config import CONFIG_FILE, ENVS, MOUNTS
from vault_tui.context import AppContext
from vault_tui.exceptions import ConfigError
from vault_tui.logger import log
from vault_tui.ui.display import Display


class Configure(Display):
    """Checkbox wizard at startup; shares stdscr with wrapper (no extra initscr)."""

    def __init__(self, stdscr: "curses._CursesWindow", ctx: AppContext):
        super().__init__(stdscr, ctx, theme="Theme - White on Blue")
        self.color_theme = curses.color_pair(3)
        self.saved_options = None
        self.load_saved_configuration()

    def _input(self):
        """Disabled — configure loop uses raw getch."""
        pass

    def draw_checkbox(self, y, x, label, is_checked):
        check_char = "[X]" if is_checked else "[ ]"
        self.screen.addstr(y, x, check_char)
        self.screen.addstr(y, x + 3, label)

    def _initial_checkboxes(self) -> dict[str, bool]:
        checkboxes: dict[str, bool] = {"Enable Vault Search": False}
        for mount in MOUNTS:
            checkboxes[f"Enable {mount} Mount"] = False
        for env_url in ENVS:
            checkboxes[env_url] = False
        checkboxes.update(
            {
                "Theme - White on Blue": False,
                "Theme - White on Black": False,
                "Theme - Yellow on Black": False,
                "Theme - Red on Black": False,
                "Run as vault-superuser account": False,
            }
        )
        return checkboxes

    def get_checkbox_values(self):
        selected_values: dict = {}
        selected_values["Mounts"] = {}
        for label, is_checked in self.checkboxes.items():
            if is_checked and "Mount" in label:
                selected_values["Mounts"][label] = True
            elif is_checked:
                selected_values[label] = True

        env_chosen = any(env_url in selected_values for env_url in ENVS)
        if not selected_values["Mounts"] or not env_chosen:
            raise ConfigError("No mount or no env selected. Try again.")

        return selected_values

    def configure(self):
        self.checkboxes = self._initial_checkboxes()
        self.current_choice = 0

        if self.saved_options:
            saved_mounts = self.saved_options.get("Mounts") or {}
            for mount in MOUNTS:
                key = f"Enable {mount} Mount"
                if key in saved_mounts:
                    self.checkboxes[key] = True
            for env_url in ENVS:
                if env_url in self.saved_options:
                    self.checkboxes[env_url] = True
            theme = next((key for key in self.saved_options if key.startswith("Theme")), None)
            if theme is not None and theme in self.checkboxes:
                self.checkboxes[theme] = True
            if "Enable Vault Search" in self.saved_options:
                self.checkboxes["Enable Vault Search"] = True

        while True:
            self.screen.clear()

            m = self._top_margin
            self.screen.addstr(2 + m, 2, "Configure Vault-Tui", curses.A_BOLD)
            y = 4 + m
            for label, is_checked in self.checkboxes.items():
                self.draw_checkbox(y, 2, label, is_checked)
                y += 1

            keys_list = list(self.checkboxes.keys())
            self.screen.attron(curses.A_REVERSE)
            self.draw_checkbox(4 + m + self.current_choice, 2, keys_list[self.current_choice], self.checkboxes[keys_list[self.current_choice]])
            self.screen.attroff(curses.A_REVERSE)

            self.screen.addstr(y + 1, 2, "Use arrow keys to navigate, Space to toggle")
            self.screen.addstr(y + 3, 2, "Press enter to select features or 'q' to exit")
            self.screen.addstr(y + 5, 2, "Options will be saved and pre-checked on next run")

            key = self.screen.getch()
            if key in (curses.KEY_UP, ord("k")):
                self.current_choice = (self.current_choice - 1) % len(self.checkboxes)
            elif key in (curses.KEY_DOWN, ord("j")):
                self.current_choice = (self.current_choice + 1) % len(self.checkboxes)
            elif key == ord(" "):
                label = keys_list[self.current_choice]
                if label in ENVS:
                    self.checkboxes[label] = not self.checkboxes[label]
                    for env_url in ENVS:
                        if env_url != label:
                            self.checkboxes[env_url] = False
                elif label == "Theme - White on Blue":
                    self.checkboxes[label] = not self.checkboxes[label]
                    self.checkboxes["Theme - White on Black"] = False
                    self.checkboxes["Theme - Yellow on Black"] = False
                    self.checkboxes["Theme - Red on Black"] = False
                elif label == "Theme - White on Black":
                    self.checkboxes[label] = not self.checkboxes[label]
                    self.checkboxes["Theme - White on Blue"] = False
                    self.checkboxes["Theme - Yellow on Black"] = False
                    self.checkboxes["Theme - Red on Black"] = False
                elif label == "Theme - Yellow on Black":
                    self.checkboxes[label] = not self.checkboxes[label]
                    self.checkboxes["Theme - White on Blue"] = False
                    self.checkboxes["Theme - White on Black"] = False
                    self.checkboxes["Theme - Red on Black"] = False
                elif label == "Theme - Red on Black":
                    self.checkboxes[label] = not self.checkboxes[label]
                    self.checkboxes["Theme - White on Blue"] = False
                    self.checkboxes["Theme - White on Black"] = False
                    self.checkboxes["Theme - Yellow on Black"] = False
                else:
                    self.checkboxes[label] = not self.checkboxes[label]
            elif key in (curses.KEY_ENTER, 10):
                selected_values = self.get_checkbox_values()
                break
            elif key == ord("q"):
                sys.exit(0)

        self.save_configuration(selected_values)

        return selected_values

    def load_saved_configuration(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                self.saved_options = json.load(f)
                log.info("Options loaded as %s", self.saved_options)
        except (IOError, OSError):
            pass

    def save_configuration(self, selected_values):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write(json.dumps(selected_values, indent=4))
