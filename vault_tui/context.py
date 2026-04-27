"""Session context passed through the UI (replaces module-level globals)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AppContext:
    """Mutable session state for one vault-tui run."""

    vault_url: str = ""
    vault_role: str = ""
    token_meta: str = ""
    current_mount: str = "secret/"
    theme_key: str | None = None

    def set_from_vault_auth(self, role: str | list | None, token_meta: str) -> None:
        """Populate role and token display from VaultAuth after login."""
        if isinstance(role, list):
            self.vault_role = ",".join(str(p) for p in role)
        elif role is not None:
            self.vault_role = str(role)
        else:
            self.vault_role = ""
        self.token_meta = token_meta
