"""Vault browse orchestration (no curses)."""

from __future__ import annotations

import importlib

from hvac import exceptions

from vault_tui.auth import VaultAuth
from vault_tui.config import DEFAULT_MOUNT
from vault_tui.context import AppContext
from vault_tui.exceptions import MOUNT_NOT_FOUND
from vault_tui.logger import log
from vault_tui.policies import Policies

# Reserved UI commands from keyboard or secret view — do not treat as path segments.
LIST_COMMAND_KEYS = frozenset(
    {
        "edit",
        "rollback",
        "add",
        "delete",
        "search",
        "mounts",
        "policies",
    }
)


class VaultInit:
    """Detect KV engine version and load the matching actions class."""

    def __init__(self, env: str):
        self.env = env
        self.client = VaultAuth().get_client(self.env)

    def get_secrets_version(self, mount: str) -> str:
        try:
            self.client.secrets.kv.v2.list_secrets(mount_point=mount, path="/")
            log.info("Version detected for %s is kv2", mount)
            return "kv2"
        except exceptions.InvalidPath:
            log.info("KVv2 list failed for %s, probing KVv1", mount)
        try:
            self.client.list(path=mount)
            log.info("Version detected for %s is kv1", mount)
            return "kv1"
        except exceptions.InvalidPath:
            log.warning("Mount %s not found or not listable as KV", mount)
            raise


class VaultBrowser:
    """Coordinates Vault API calls and the Display layer."""

    def __init__(
        self,
        ctx: AppContext,
        vault_init: VaultInit,
        display,
        env: str,
        mounts_to_show: list,
    ):
        self.ctx = ctx
        self.init = vault_init
        self.actions = None
        self.display = display
        self.env = env
        self.mounts_to_show = mounts_to_show
        self.policies = Policies(self.env)
        self.path = ctx.current_mount or DEFAULT_MOUNT
        self.history: list[str] = []

    def _root_path(self) -> str:
        return self.ctx.current_mount or DEFAULT_MOUNT

    def _ensure_mount_for_path(self, full_path: str) -> None:
        """Align actions + ctx with the mount that owns full_path (search hits are mount-qualified)."""
        matched = None
        for mount in sorted(self.mounts_to_show, key=len, reverse=True):
            if full_path.startswith(mount):
                matched = mount
                break
        if matched is None:
            log.warning("Path %s did not match any enabled mount; KV calls may use the wrong engine", full_path)
            return
        if self.ctx.current_mount == matched and getattr(self.actions, "mount", None) == matched:
            return
        self.ctx.current_mount = matched
        ver = self.init.get_secrets_version(matched)
        module = importlib.import_module(f"vault_tui.{ver}")
        actions_cls = getattr(module, ver.capitalize())
        self.actions = actions_cls(env=self.env, path="/", mount=matched)

    def process_user_action(self, secret_list=None, secret=None):
        option = None
        from_list = False

        if secret_list is not None:
            from_list = True
            try:
                result = self.display.show_vault_result(self.path, secret_list)
                if result is None:
                    return
                option, _ = result
            except TypeError:
                self.query_vault(self._root_path())
                return
        elif secret is not None:
            result = self.display.show_secret_result(self.path, secret)
            if result is None:
                return
            option, _ = result
        else:
            return

        if option is None:
            return

        match option:
            case "edit":
                edited_secret = self.display.edit_secret(secret)
                if edited_secret:
                    self.actions.write_secret(self.path, edited_secret)
                    self.history = []
                self.query_vault(self._root_path())
                return
            case "rollback":
                metadata = self.actions.get_secret_metadata(self.path)
                version = metadata["data"]["metadata"]["version"]
                do_rollback = self.display.rollback_secret(self.path, version)
                if do_rollback:
                    new_version = version - 1
                    self.actions.rollback_secret(self.path, new_version)
                    self.query_vault(self.path)
                else:
                    if self.history:
                        self.query_vault(self.history[-1])
                    else:
                        self.query_vault(self._root_path())
                return
            case "add" | "delete":
                try:
                    secret_ad = self.display.add_or_delete_secret(self.path)
                    if secret_ad:
                        if option == "add":
                            edited_secret = self.display.edit_secret(secret_ad)
                            if edited_secret:
                                self.actions.write_secret(secret_ad, edited_secret)
                                self.history = []
                        if option == "delete":
                            self.actions.delete_secret(secret_ad)
                            self.history = []
                    else:
                        self.history = []
                except TypeError:
                    self.history = []
                    self.query_vault(self._root_path())
                    return
                self.history = []
                self.query_vault(self._root_path())
                return
            case "back":
                try:
                    self.history.pop()
                    self.query_vault(self.history[-1])
                except IndexError:
                    self.query_vault(self._root_path())
                return
            case "search":
                search = self.display.show_search_vault()
                if not search:
                    self.query_vault(self.path)
                    return
                results = self.actions.search_vault(search)
                sel, _ = self.display.show_vault_result(self.path, results)
                if sel == "back":
                    self.query_vault(self._root_path())
                elif sel in LIST_COMMAND_KEYS:
                    self.query_vault(self.path)
                else:
                    self._ensure_mount_for_path(sel)
                    self.path = sel
                    self.history = [sel]
                    self.query_vault(self.path)
                return
            case "policies":
                plist = self.policies.list_policies()
                pol_opt, _ = self.display.show_policy_menu(plist)
                if pol_opt:
                    rules = self.policies.read_policy(pol_opt)
                    self.display.show_policy_view(pol_opt, rules)
                self.query_vault(self.path)
                return
            case "mounts":
                self.history = []
                self.show_mounts()
                return

        if from_list and isinstance(option, str) and option not in LIST_COMMAND_KEYS and option != "back":
            self.path = f"{self.path}{option}"
            self.history.append(self.path)
            self.query_vault(self.path)

    def query_vault(self, path: str):
        self.path = path
        result = self.actions.get_secret_list(path)
        if result == "Forbidden":
            self.display.show_error_msg(" ! Vault policy does not allow you to access this item")
            self.history = []
            self.show_mounts()
            return
        if result == MOUNT_NOT_FOUND:
            self.display.show_error_msg(
                " ! Mount not found or not a KV secrets engine. Left arrow returns to mounts."
            )
            self.history = []
            self.show_mounts()
            return
        if isinstance(result, list):
            self.process_user_action(secret_list=result)
        else:
            self.process_user_action(secret=result)

    def show_mounts(self):
        try:
            selected, _ = self.display.show_vault_result("/", self.mounts_to_show)
            if selected not in self.mounts_to_show:
                self.show_mounts()
                return
            ver = self.init.get_secrets_version(selected)
            self.ctx.current_mount = selected
            module = importlib.import_module(f"vault_tui.{ver}")
            actions_cls = getattr(module, ver.capitalize())
            self.actions = actions_cls(env=self.env, path="/", mount=selected)
            self.query_vault(selected)
        except exceptions.InvalidPath:
            self.display.show_error_msg(
                " ! Mount not found or not accessible. Left arrow returns to mounts."
            )
            self.show_mounts()
        except (TypeError, exceptions.Forbidden):
            self.query_vault(self.ctx.current_mount or DEFAULT_MOUNT)
