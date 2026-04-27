"""Curses display and input (no Vault API calls)."""

from __future__ import annotations

import json
import os
import sys
import time
import curses
from curses.textpad import Textbox, rectangle

from editor.editor import Editor

from vault_tui.app.secrets_utils import extract_keyfile_payload
from vault_tui.config import EXPORT_DIR, PACKAGE_DIR
from vault_tui.context import AppContext
from vault_tui.indexer import Indexer
from vault_tui.logger import log


class Display:
    """Renders screens and collects user input; uses stdscr from curses.wrapper (no initscr)."""

    KEYS_ENTER = (curses.KEY_ENTER, ord("\n"), ord("\r"))
    KEYS_UP = (curses.KEY_UP, ord("k"))
    KEYS_DOWN = (curses.KEY_DOWN, ord("j"))
    KEYS_LEFT = curses.KEY_LEFT
    KEYS_SELECT = (curses.KEY_RIGHT, ord(" "))
    KEYS_BACKSPACE = curses.KEY_BACKSPACE

    def __init__(self, stdscr: "curses._CursesWindow", ctx: AppContext, theme: str | None = None):
        self.screen = stdscr
        self.ctx = ctx
        self.theme = theme
        self.prompt = "=>"
        self.index = 0
        self.menu_list: list = []
        self._setup_curses()

        self.themes = {
            "Theme - White on Black": curses.color_pair(8),
            "Theme - Yellow on Black": curses.color_pair(10),
            "Theme - Red on Black": curses.color_pair(11),
            "Theme - White on Blue": curses.color_pair(3),
        }
        self.color_theme = self.themes.get(theme, curses.color_pair(3))

    def _setup_curses(self) -> None:
        curses.noecho()
        curses.cbreak()
        self.screen.keypad(True)
        # stdscr must not scroll: scrollok(True) lets the whole window shift up and hides row 0 (header)
        # on some terminals (iTerm2, shells with status integrations, etc.).
        self.screen.scrollok(False)
        curses.start_color()
        self.screen.border(0)
        curses.init_pair(1, curses.COLOR_RED, curses.COLOR_WHITE)
        curses.init_pair(2, curses.COLOR_GREEN, curses.COLOR_BLACK)
        curses.init_pair(3, curses.COLOR_WHITE, curses.COLOR_BLUE)
        curses.init_pair(4, curses.COLOR_BLUE, curses.COLOR_BLACK)
        curses.init_pair(5, curses.COLOR_BLACK, curses.COLOR_BLUE)
        curses.init_pair(6, curses.COLOR_GREEN, curses.COLOR_WHITE)
        curses.init_pair(7, curses.COLOR_BLACK, curses.COLOR_WHITE)
        curses.init_pair(8, curses.COLOR_WHITE, curses.COLOR_BLACK)
        curses.init_pair(9, curses.COLOR_BLACK, curses.COLOR_GREEN)
        curses.init_pair(10, curses.COLOR_YELLOW, curses.COLOR_BLACK)
        curses.init_pair(11, curses.COLOR_RED, curses.COLOR_BLACK)
        self.height, self.width = self.screen.getmaxyx()
        # Blank line(s) above the header: helps when row 0 is clipped or eaten by the terminal UI.
        # Set VAULT_TUI_TOP_MARGIN=0 to pin the bar back to the top edge.
        self._top_margin = max(0, min(5, int(os.environ.get("VAULT_TUI_TOP_MARGIN", "1"))))
        self.screen.bkgd(curses.color_pair(3))

    def refresh_geometry(self) -> None:
        self.height, self.width = self.screen.getmaxyx()

    def _pad_fullwidth_top(self) -> int:
        """First screen row used by full-width pads (below header band)."""
        return 2 + self._top_margin

    def _pad_visible_rows(self, smaxrow: int) -> int:
        """Number of screen rows in [pt, smaxrow] for pad refresh math."""
        pt = self._pad_fullwidth_top()
        return max(1, smaxrow - pt + 1)

    def _get_choice(self):
        return self.menu_list[self.index], self.index

    def _go_left(self):
        return "back", self.index

    def _go_up(self):
        self.index -= 1
        if self.index < 0:
            self.index = len(self.menu_list) - 1

    def _go_down(self):
        self.index += 1
        if self.index >= len(self.menu_list):
            self.index = 0

    def _jump_to(self, alpha):
        for idx, item in enumerate(self.menu_list):
            if item.lower().startswith(alpha.lower()):
                self.index = idx

    def _get_option_lines(self):
        lines = []
        for index, option in enumerate(self.menu_list):
            prefix = self.prompt if index == self.index else len(self.prompt) * " "
            lines.append(f"{prefix} {option}")
        return lines

    def _get_lines(self):
        option_lines = self._get_option_lines()
        current_line = self.index + 1
        return option_lines, current_line

    def _header(self, location: str) -> None:
        env_display = self.ctx.vault_url or ""
        role_display = self.ctx.vault_role or ""
        indexer_status = Indexer.indexer_status
        t = self._top_margin

        for row in range(t):
            self.screen.addstr(row, 0, " " * self.width, self.color_theme)
        self.screen.addstr(t, 0, " " * self.width, curses.color_pair(1))
        self.screen.addstr(self.height - 1, 0, " " * (self.width - 1), curses.color_pair(1))
        self.screen.addstr(t, 0, location, curses.color_pair(1))
        self.screen.addstr(t, len(location) + 5, f"ENV:{env_display}", curses.color_pair(1))
        self.screen.addstr(
            t,
            len(location) + 5 + len(env_display) + 8,
            f"Role:{role_display}",
            curses.color_pair(1),
        )
        indexer_placement = len(location) + 8 + len(env_display) + 8 + len(role_display) + 9

        indexer_status_map = {
            "Disabled": (t, indexer_placement, "Vault Search Disabled", curses.color_pair(7) | curses.A_BOLD),
            "Indexing": (t, indexer_placement, "Vault Indexing", curses.color_pair(1) | curses.A_BLINK),
            "Completed": (t, indexer_placement, "Vault Indexing Complete", curses.color_pair(6) | curses.A_BOLD),
        }
        status = indexer_status_map.get(
            indexer_status,
            (t, indexer_placement, str(indexer_status), curses.color_pair(7) | curses.A_BOLD),
        )
        self.screen.addstr(status[0], status[1], status[2], status[3])

    def _footer(self) -> None:
        hints = (
            " Navigate=arrows, Select=Enter, Mounts=m, "
            "Jump=y, Search=s, Add=a, Delete=d, Edit=e, "
            "Rollback=r, Write=w, Help=h, Token=t, Quit=q"
        )
        admin_hints = (
            " Navigate=arrows, Select=Enter, Mounts=m, "
            "Jump=y, Search=s, Add=a, Delete=d, Edit=e, "
            "Rollback=r, Write=w, Help=h, Token=t, Policies=p, Quit=q"
        )
        role = self.ctx.vault_role or ""
        if "super-user" in role:
            self.screen.addstr(self.height - 1, 0, admin_hints, curses.A_BOLD | curses.color_pair(1))
        else:
            self.screen.addstr(self.height - 1, 0, hints, curses.A_BOLD | curses.color_pair(1))

    def _input(self):
        char = self.screen.getch()
        if char in Display.KEYS_UP:
            self._go_up()
        elif char in Display.KEYS_DOWN:
            self._go_down()
        elif char == curses.KEY_LEFT:
            return self._go_left()
        elif char == curses.KEY_RIGHT:
            return self._get_choice()
        elif char in (curses.KEY_ENTER, 10):
            return self._get_choice()
        elif char == curses.KEY_BACKSPACE:
            self._go_left()
        elif char == ord("y"):
            alpha = self.screen.get_wch()
            self._jump_to(alpha)
        elif char == curses.KEY_RESIZE:
            curses.resize_term(*self.screen.getmaxyx())
            self.refresh_geometry()
            self.screen.clear()
            self.screen.refresh()
        elif char == ord("a"):
            return "add", 0
        elif char == ord("d"):
            return "delete", 0
        elif char == ord("s"):
            return "search", 0
        elif char == ord("m"):
            return "mounts", 0
        elif char == ord("h"):
            self.show_help()
        elif char == ord("t"):
            self.show_token()
        elif char == ord("p"):
            return "policies", 0
        elif char == ord("q"):
            curses.endwin()
            sys.exit(0)

    def show_help(self):
        help_path = PACKAGE_DIR / "help.txt"
        with open(help_path, "r", encoding="utf-8") as f:
            help_info = f.read()

        mypad_height = len(help_info)
        mypad = curses.newpad(mypad_height, self.width)
        mypad.bkgd(curses.color_pair(2))
        mypad.scrollok(1)
        mypad_pos = 0
        pc = 4

        def mypad_refresh() -> None:
            pt = self._pad_fullwidth_top()
            mypad.refresh(mypad_pos, 0, pt, pc, self.height - 4, self.width - 4)

        try:
            mypad.addstr(help_info)
            mypad_refresh()
            while True:
                char = self.screen.getch()
                if char == curses.KEY_DOWN:
                    vis = self._pad_visible_rows(self.height - 4)
                    mypad_pos = min(mypad_pos + 1, max(0, mypad_height - vis))
                    mypad_refresh()
                elif char == curses.KEY_UP:
                    mypad_pos = max(mypad_pos - 1, 0)
                    mypad_refresh()
                elif char == curses.KEY_RESIZE:
                    self.refresh_geometry()
                    vis = self._pad_visible_rows(self.height - 4)
                    mypad_pos = min(mypad_pos, max(0, mypad_height - vis))
                    mypad_refresh()
                elif char < 256 and chr(char) == "q":
                    curses.endwin()
                    sys.exit(0)
                elif char == curses.KEY_LEFT:
                    return self._go_left()
        except KeyboardInterrupt:
            pass

    def show_token(self):
        tokenpad_height = max(1, len(self.ctx.token_meta or ""))
        tokenpad = curses.newpad(tokenpad_height, self.width)
        tokenpad.bkgd(curses.color_pair(2))
        tokenpad.scrollok(1)
        tokenpad_pos = 0
        pc = 4

        def tokenpad_refresh() -> None:
            pt = self._pad_fullwidth_top()
            tokenpad.refresh(tokenpad_pos, 0, pt, pc, self.height - 4, self.width - 4)

        try:
            tokenpad.addstr(self.ctx.token_meta or "")
            tokenpad_refresh()
            while True:
                char = self.screen.getch()
                if char == curses.KEY_DOWN:
                    vis = self._pad_visible_rows(self.height - 4)
                    tokenpad_pos = min(tokenpad_pos + 1, max(0, tokenpad_height - vis))
                    tokenpad_refresh()
                elif char == curses.KEY_UP:
                    tokenpad_pos = max(tokenpad_pos - 1, 0)
                    tokenpad_refresh()
                elif char == curses.KEY_RESIZE:
                    self.refresh_geometry()
                    vis = self._pad_visible_rows(self.height - 4)
                    tokenpad_pos = min(tokenpad_pos, max(0, tokenpad_height - vis))
                    tokenpad_refresh()
                elif char < 256 and chr(char) == "q":
                    curses.endwin()
                    sys.exit(0)
                elif char == curses.KEY_LEFT:
                    return self._go_left()
        except KeyboardInterrupt:
            pass

    def vault_login(self, admin=False):
        while True:
            self.screen.erase()
            self.screen.bkgd(self.color_theme)
            self._header(location=" Auth")
            self._footer()

            title = "Vault Login"[: self.width - 1]
            start_x_title = int((self.width // 2) - (len(title) // 2) - len(title) % 2)
            start_y = int((self.height // 2) - 6)
            user_box_x = int((self.width // 2) - 30 // 2 - 30 % 2)
            user_box_y = int((self.height // 2) - 4)
            pw_box_x = int((self.width // 2) - 30 // 2 - 30 % 2)
            pw_box_y = int((self.height // 2) - 2)

            self.screen.addstr(start_y, start_x_title - 6, title, curses.A_BOLD)
            self.screen.refresh()

            if admin:
                self.screen.addstr(user_box_y, user_box_x - 30, "Enter <name>-vault-superuser:")
            else:
                self.screen.addstr(user_box_y, user_box_x - 20, "Enter OKTA User:")

            self.screen.move(user_box_y, user_box_x)
            curses.echo()
            curses.nocbreak()
            self.screen.refresh()
            username = ""
            while True:
                ch = self.screen.getch()
                if ch == ord("\n"):
                    break
                if ch in (curses.KEY_BACKSPACE, curses.ascii.DEL, curses.ascii.BS) or ch == 127:
                    if username:
                        username = username[:-1]
                        self.screen.delchar()
                else:
                    username += chr(ch)

            self.screen.addstr(pw_box_y, pw_box_x - 20, "Enter OKTA Pass:")
            self.screen.move(pw_box_y, pw_box_x)
            self.screen.refresh()
            curses.curs_set(0)
            curses.cbreak()
            curses.noecho()
            passwd = ""
            while True:
                ch = self.screen.getch()
                if ch == ord("\n"):
                    break
                if ch in (curses.KEY_BACKSPACE, curses.ascii.DEL, curses.ascii.BS) or ch == 127:
                    if passwd:
                        passwd = passwd[:-1]
                        cy, cx = self.screen.getyx()
                        self.screen.delch(cy, cx - 1)
                else:
                    passwd += chr(ch)
                    self.screen.addstr("*")

            curses.echo()
            curses.nocbreak()
            curses.curs_set(1)
            self.screen.addstr(pw_box_y + 8, pw_box_x, "Authenticating...")
            self.screen.refresh()
            return username, passwd

    def show_error_msg(self, error):
        height = 1
        width = len(error) + 5
        start_y = (self.height - height) // 2
        start_x = (self.width - width) // 2
        errwin = curses.newwin(height, width, start_y, start_x)
        try:
            errwin.addstr(error)
            errwin.refresh()

            while True:
                char = self.screen.getch()
                if char < 256 and chr(char) == "q":
                    curses.endwin()
                    sys.exit(0)
                elif char == ord("h"):
                    self.show_help()
                elif char == curses.KEY_LEFT:
                    return self._go_left()

        except Exception as err:
            log.error("Error thrown: %s", err)

    def show_vault_result(self, path, secret_list):
        self.index = 0
        self.menu_list = secret_list

        while True:
            self.refresh_geometry()
            self.screen.erase()
            self.screen.bkgd(self.color_theme)
            self._header(location=" Browse")
            self._footer()

            m = self._top_margin
            y = 1
            max_rows = self.height - 7 - m
            lines, current_line = self._get_lines()
            scroll_top = 0
            if current_line > max_rows:
                scroll_top = current_line - max_rows
            lines_to_draw = lines[scroll_top : scroll_top + max_rows]

            self.screen.addstr(3 + m, 5, f"Path: {path}", curses.A_BOLD)
            for _, line in enumerate(lines_to_draw):
                attr = curses.A_BOLD if "=>" in line else curses.A_NORMAL
                self.screen.addstr(4 + y + m, 5, f"{line}", attr)
                y += 1
            self.screen.refresh()
            last_cur = curses.curs_set(0)
            try:
                option, index = self._input()
                return option, index
            except TypeError:
                if last_cur:
                    curses.curs_set(last_cur)

    def show_secret_result(self, path, item):
        text = item if isinstance(item, str) else str(item)
        if not text:
            text = "(empty)"
        mypad_height = max(1, len(text))
        mypad = curses.newpad(mypad_height, self.width)
        mypad.bkgd(self.color_theme)
        mypad.scrollok(1)
        mypad_pos = 0

        def _secret_pad_vis() -> int:
            return self._pad_visible_rows(self.height - 3)

        def _secret_pad_refresh() -> None:
            pt = self._pad_fullwidth_top()
            mypad.refresh(mypad_pos, 0, pt, 0, self.height - 3, self.width)

        try:
            mypad.addstr(0, 2, f"Viewing: {path}\n\n", curses.A_BOLD | curses.A_UNDERLINE)
            mypad.addstr(2, 0, text)
        except curses.error as err:
            log.warning("show_secret_result pad write failed: %s", err)
            return self.show_error_msg(" ! Could not display secret. Left arrow to return.")

        try:
            _secret_pad_refresh()

            while True:
                char = self.screen.getch()
                if char == curses.KEY_DOWN:
                    vis = _secret_pad_vis()
                    mypad_pos = min(mypad_pos + 1, max(0, mypad_height - vis))
                    _secret_pad_refresh()
                elif char == curses.KEY_UP:
                    mypad_pos = max(mypad_pos - 1, 0)
                    _secret_pad_refresh()
                elif char < 256 and chr(char) == "q":
                    curses.endwin()
                    sys.exit(0)
                elif char == curses.KEY_RESIZE:
                    self.refresh_geometry()
                    vis = _secret_pad_vis()
                    mypad_pos = min(mypad_pos, max(0, mypad_height - vis))
                    _secret_pad_refresh()
                elif char == ord("s"):
                    return "search", 0
                elif char == ord("h"):
                    self.show_help()
                elif char == curses.KEY_LEFT:
                    return self._go_left()
                elif char == ord("e"):
                    return "edit", 0
                elif char == ord("r"):
                    return "rollback", 0
                elif char == ord("w"):
                    secret_name = path.split("/")[-1]
                    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
                    dest = EXPORT_DIR / secret_name
                    with open(dest, "w", encoding="utf-8") as exported_secret:
                        # Match top-level "keyfile" only — substring "keyfile" in other keys/values
                        use_keyfile = False
                        try:
                            parsed = json.loads(text)
                            use_keyfile = isinstance(parsed, dict) and "keyfile" in parsed
                        except (json.JSONDecodeError, TypeError):
                            pass
                        if use_keyfile:
                            contents = extract_keyfile_payload(text)
                            exported_secret.write(contents)
                        else:
                            exported_secret.write(text)

                        self.show_error_msg(f" {secret_name} was downloaded to {dest}. Hit back arrow twice.")
        except KeyboardInterrupt:
            pass
        return None, None

    def edit_secret(self, secret):
        edited_secret = ""
        while True:
            self.screen.erase()
            self.screen.bkgd(curses.color_pair(8))
            self.screen.refresh()
            if edited_secret:
                secret = edited_secret
            try:
                edited_secret = Editor(
                    self.screen,
                    win_size=(self.height, self.width),
                    inittext=secret,
                    box=True,
                    title="ctrl-c to quit, ctrl-x to save ",
                )()
            except Exception as err:
                log.error(err)
                sys.exit(1)
            self.screen.bkgd(curses.color_pair(3))
            self.screen.refresh()
            if edited_secret == secret:
                return False
            if edited_secret != secret:
                try:
                    new_secret = json.loads(edited_secret)
                    break
                except json.decoder.JSONDecodeError:
                    self.show_error_msg(" ! Invalid JSON. Press left arrow to retry ")

        return new_secret

    def add_or_delete_secret(self, path):
        while True:
            self.screen.erase()
            self.screen.bkgd(self.color_theme)
            self._header(location=" Add or Delete")
            self._footer()

            m = self._top_margin
            title = "Add or Delete Secret"[: self.width - 1]

            self.screen.addstr(5 + m, 5, title, curses.A_BOLD)
            self.screen.addstr(6 + m, 5, "Append name of secret to add or delete to displayed path and hit enter.")
            self.screen.refresh()

            self.screen.addstr(10 + m, 5, "Enter name of secret: ")
            self.screen.move(10 + m, 5)
            self.screen.addstr(10 + m, 30, path, curses.A_BOLD)
            curses.curs_set(1)
            curses.echo()
            curses.nocbreak()
            self.screen.refresh()
            new_secret_name = ""

            while True:
                char = self.screen.getch()
                if char == ord("\n"):
                    break
                if char in (curses.KEY_BACKSPACE, curses.ascii.DEL, curses.ascii.BS) or char == 127:
                    if new_secret_name:
                        new_secret_name = new_secret_name[:-1]
                        self.screen.delchar()
                else:
                    new_secret_name += chr(char)

            curses.noecho()
            curses.cbreak()
            self.screen.refresh()
            if not new_secret_name:
                return None

            self.screen.addstr(12 + m, 5, "Is this correct?")
            self.screen.addstr(12 + m, 22, "[Y/N]", curses.A_BOLD)
            self.screen.refresh()
            char = self.screen.getch()
            if char in (ord("y"), ord("Y")):
                return f"{path}{new_secret_name}"
            if char in (ord("n"), ord("N")):
                return None

    def rollback_secret(self, secret, version):
        while True:
            self.screen.erase()
            self._header(location=" Rollback")
            self._footer()
            m = self._top_margin
            self.screen.addstr(5 + m, 5, "Rollback secret to previous version? [Y/N]")
            self.screen.addstr(7 + m, 5, f"Current version: {version}")
            char = self.screen.getch()
            if char == ord("q"):
                sys.exit(0)
            elif char in (ord("y"), ord("Y")):
                return True
            elif char in (ord("n"), ord("N")):
                return False

    def show_search_vault(self):
        while True:
            self.screen.erase()
            self._header(location=" Search")
            self._footer()
            middle_row = int(self.height / 2)
            middle_column = int(self.width / 2)

            indexer_status = Indexer.indexer_status
            if indexer_status == "Disabled":
                message = " Vault Search was not enabled at startup"
                half_length_of_message = int(len(message) / 2)
                x_position = middle_column - half_length_of_message
                self.screen.addstr(middle_row, x_position, message, curses.A_BOLD)
                self.screen.refresh()
                curses.napms(3000)
                return None

            while True:
                indexer_status = Indexer.indexer_status
                if "Indexing" in indexer_status:
                    message = " Vault is still being indexed. Wait for the search box to appear."
                    half_length_of_message = int(len(message) / 2)
                    x_position = middle_column - half_length_of_message
                    self.screen.addstr(middle_row, x_position, message, curses.A_BOLD)
                    self.screen.refresh()
                    time.sleep(2)
                else:
                    break

            self.screen.erase()
            self._header(location=" Search")
            self._footer()
            m = self._top_margin
            self.screen.addstr(
                5 + m,
                0,
                "Enter keyword to search vault keys. Enter to search or esc to cancel ",
                self.color_theme,
            )
            editwin = curses.newwin(2, 30, 2 + m, 1)
            rectangle(self.screen, 1 + m, 0, 1 + 2 + 1 + m, 1 + 30 + 1)
            self.screen.refresh()

            box = Textbox(editwin, insert_mode=True)

            def validate(char):
                escape = 27
                if char == escape:
                    char = curses.ascii.BEL
                elif char == 10:
                    return 7
                elif char in (curses.KEY_BACKSPACE, curses.ascii.DEL):
                    char = curses.KEY_BACKSPACE
                elif char == curses.KEY_RESIZE:
                    char = curses.ascii.BEL
                return char

            box.edit(validate)

            curses.curs_set(0)
            curses.set_escdelay(1000)
            search_term = box.gather().strip()
            if not search_term:
                return None
            return search_term

    def show_policy_menu(self, policy_list):
        self.menu_list = policy_list
        while True:
            self.screen.erase()
            self.screen.bkgd(self.color_theme)
            self._header(location=" Policies")
            self._footer()
            m = self._top_margin
            self.screen.addstr(4 + m, 5, "Vault Policies", curses.A_BOLD)
            y = 1
            max_rows = self.height - 7 - m
            lines, current_line = self._get_lines()
            scroll_top = 0
            if current_line > max_rows:
                scroll_top = current_line - max_rows
            lines_to_draw = lines[scroll_top : scroll_top + max_rows]

            for _, line in enumerate(lines_to_draw):
                attr = curses.A_BOLD if "=>" in line else curses.A_NORMAL
                self.screen.addstr(4 + y + m, 5, f"{line}", attr)
                y += 1
            self.screen.refresh()
            last_cur = curses.curs_set(0)
            try:
                option, index = self._input()
                return option, index
            except TypeError:
                if last_cur:
                    curses.curs_set(last_cur)

    def show_policy_view(self, policy, data):
        mypad_height = max(1, len(data))
        mypad = curses.newpad(mypad_height, self.width)
        mypad.bkgd(self.color_theme)
        mypad.scrollok(1)
        mypad_pos = 0

        def _policy_pad_vis() -> int:
            return self._pad_visible_rows(self.height - 3)

        def _policy_pad_refresh() -> None:
            pt = self._pad_fullwidth_top()
            mypad.refresh(mypad_pos, 0, pt, 0, self.height - 3, self.width)

        try:
            mypad.addstr(0, 2, f"Viewing: {policy}\n\n", curses.A_BOLD | curses.A_UNDERLINE)
            mypad.addstr(2, 0, data)
            _policy_pad_refresh()

            while True:
                char = self.screen.getch()
                if char == curses.KEY_DOWN:
                    vis = _policy_pad_vis()
                    mypad_pos = min(mypad_pos + 1, max(0, mypad_height - vis))
                    _policy_pad_refresh()
                elif char == curses.KEY_UP:
                    mypad_pos = max(mypad_pos - 1, 0)
                    _policy_pad_refresh()
                elif char < 256 and chr(char) == "q":
                    curses.endwin()
                    sys.exit(0)
                elif char == curses.KEY_RESIZE:
                    self.refresh_geometry()
                    vis = _policy_pad_vis()
                    mypad_pos = min(mypad_pos, max(0, mypad_height - vis))
                    _policy_pad_refresh()
                elif char == curses.KEY_LEFT:
                    return "back"
        except KeyboardInterrupt:
            pass
        return None
