"""CLI entry: wires curses.wrapper, AppContext, auth, and VaultBrowser."""

from __future__ import annotations

import curses

import click

from vault_tui.app.browser import VaultBrowser, VaultInit
from vault_tui.auth import VaultAuth
from vault_tui.context import AppContext
from vault_tui.indexer import Indexer
from vault_tui.logger import log
from vault_tui.ui.configure import Configure
from vault_tui.ui.display import Display


def main(stdscr, **kwargs):
    ctx = AppContext()
    configure = Configure(stdscr, ctx)
    features = configure.configure()
    log.info("Features: %s", features)

    vault_url = next((key for key in features if key.startswith("https")), None) or ""
    ctx.vault_url = vault_url
    theme = next((key for key in features if key.startswith("Theme")), None)
    ctx.theme_key = theme

    display = Display(stdscr, ctx, theme=theme)

    if "Run as vault-superuser account" in features:
        client = VaultAuth().get_client(vault_url)
        if not client:
            username, password = display.vault_login(admin=True)
            VaultAuth().get_token_with_okta(vault_url, username, password)
    else:
        client = VaultAuth().get_client(vault_url)
        if not client:
            username, password = display.vault_login(admin=False)
            VaultAuth().get_token_with_okta(vault_url, username, password)

    vault_url = VaultAuth.effective_vault_url or vault_url
    ctx.vault_url = vault_url

    ctx.set_from_vault_auth(VaultAuth.vault_role, VaultAuth.token_meta or "")

    mounts_to_show = []
    for enabled_mount in features["Mounts"]:
        mounts_to_show.append(enabled_mount.split()[1])

    if "Enable Vault Search" in features:
        Indexer(vault_url, "Indexing", mounts_to_show)
    else:
        Indexer(vault_url, "Disabled", "")

    browser = VaultBrowser(ctx, VaultInit(vault_url), display, vault_url, mounts_to_show)
    browser.show_mounts()


@click.command()
def cli(**kwargs):
    """Vault TUI client."""
    curses.wrapper(main, **kwargs)


if __name__ == "__main__":
    cli()
