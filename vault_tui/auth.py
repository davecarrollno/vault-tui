"""Auth module for vault-tui"""

import json
import os
from pathlib import Path

import hvac
from dotenv import dotenv_values

from vault_tui.config import VAULT_ENV_FILE
from vault_tui.logger import log


def _normalize_vault_url(url: str) -> str:
    """Strip whitespace and trailing slashes for stable URL comparison."""
    return url.strip().rstrip("/")


class VaultAuth:
    """Handle Vault Auth for all classes using a Singleton"""

    """We want to try to auth just once to Vault yet have many
       client calls from various classes and modules so we can
       re-use the same instance and same token"""

    _instance = None
    client = None
    vault_role = None
    token_meta = None
    #: URL used for the active client (selected ENVS URL or legacy VAULT_ADDR)
    effective_vault_url: str | None = None

    def get_vault_token_with_dotenv_auth(self, env):
        """Return a token from `.vault/.env` whose key matches ``env`` after URL normalization."""
        if not env or not isinstance(env, str):
            return None
        target = _normalize_vault_url(env)
        if not target:
            return None
        try:
            vault_dotenv_values = dotenv_values(VAULT_ENV_FILE)
        except OSError as e:
            log.warning("Could not read %s: %s", VAULT_ENV_FILE, e)
            return None
        for key, value in vault_dotenv_values.items():
            if not key or not isinstance(key, str):
                continue
            if _normalize_vault_url(key) != target:
                continue
            if value is None:
                continue
            token = str(value).strip()
            if not token:
                continue
            return token
        return None

    def update_vault_token(self, env, token):
        """Merge-update ``.env`` so each configured Vault URL keeps its token (same volume/dir)."""
        env = env.strip()
        path = Path(VAULT_ENV_FILE)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            vault_dotenv_values: dict = dict(dotenv_values(path))
        except OSError:
            vault_dotenv_values = {}
        norm = _normalize_vault_url(env)
        for k in list(vault_dotenv_values.keys()):
            if k and isinstance(k, str) and _normalize_vault_url(k) == norm:
                del vault_dotenv_values[k]
        vault_dotenv_values[env] = token
        lines = [
            f"{k}={v}"
            for k, v in vault_dotenv_values.items()
            if k and v is not None and str(v).strip() != ""
        ]
        if not lines:
            return
        try:
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as e:
            log.warning("Could not write %s: %s", path, e)

    def _sync_identity_from_token(self) -> None:
        assert self.client is not None
        current_token = self.client.lookup_token()
        VaultAuth.token_meta = json.dumps(current_token, indent=4)
        VaultAuth.vault_role = current_token["data"]["meta"]["policies"]

    def _try_hvac_client(self, url: str, token: str) -> hvac.Client | None:
        """Return an authenticated client, or None if the token is missing or rejected."""
        url = url.strip()
        token = token.strip()
        if not url or not token:
            return None
        try:
            client = hvac.Client(url=url, token=token)
            if not client.is_authenticated():
                log.warning("Vault token rejected for URL %s", url)
                return None
            return client
        except Exception as e:
            log.warning("Could not connect to Vault at %s: %s", url, e)
            return None

    def _try_client_from_vault_env_vars(self) -> hvac.Client | None:
        """Use VAULT_ADDR + VAULT_TOKEN from the process environment (e.g. Docker ENV / host export)."""
        addr = os.environ.get("VAULT_ADDR", "").strip()
        token = os.environ.get("VAULT_TOKEN", "").strip()
        client = self._try_hvac_client(addr, token)
        if client is not None:
            log.info("Authenticated using VAULT_ADDR and VAULT_TOKEN from the environment")
        return client

    def get_client(self, env):
        """Resolve client for a selected Vault URL (https) via .env first, then same-URL env vars."""
        if self.client is not None:
            return self.client

        env_stripped = (env or "").strip()

        if env_stripped.startswith("https://"):
            token = self.get_vault_token_with_dotenv_auth(env_stripped)
            if token:
                client = self._try_hvac_client(env_stripped, token)
                if client is not None:
                    self.client = client
                    VaultAuth.effective_vault_url = _normalize_vault_url(env_stripped)
                    log.info(
                        "Authenticated using token from %s for the selected Vault URL",
                        VAULT_ENV_FILE,
                    )
                    self._sync_identity_from_token()
                    return self.client

            addr = os.environ.get("VAULT_ADDR", "").strip()
            token_env = os.environ.get("VAULT_TOKEN", "").strip()
            if (
                addr
                and token_env
                and _normalize_vault_url(addr) == _normalize_vault_url(env_stripped)
            ):
                client = self._try_hvac_client(addr, token_env)
                if client is not None:
                    self.client = client
                    VaultAuth.effective_vault_url = _normalize_vault_url(env_stripped)
                    log.info(
                        "Authenticated using VAULT_ADDR/VAULT_TOKEN from the environment "
                        "(same URL as selected in the UI)"
                    )
                    self._sync_identity_from_token()
                    return self.client

            self.client = None
            return False

        client = self._try_client_from_vault_env_vars()
        if client is not None:
            self.client = client
            addr = os.environ["VAULT_ADDR"].strip()
            VaultAuth.effective_vault_url = _normalize_vault_url(addr)
            self._sync_identity_from_token()
            return self.client

        token = self.get_vault_token_with_dotenv_auth(env_stripped)
        if not token:
            self.client = None
            return False
        url_for_client = env_stripped or os.environ.get("VAULT_ADDR", "").strip()
        if not url_for_client:
            self.client = None
            return False
        self.client = self._try_hvac_client(url_for_client, token)
        if self.client is None:
            return False
        VaultAuth.effective_vault_url = _normalize_vault_url(url_for_client)
        self._sync_identity_from_token()
        return self.client

    def get_token_with_okta(self, env, username, password):
        """auth to vault if no env creds found using okta"""

        self.client = hvac.Client(url=env)
        vault_response = self.client.auth.okta.login(username=username, password=password)
        if not vault_response:
            self.client = None
            return False
        token = vault_response["auth"]["client_token"]
        self._sync_identity_from_token()
        VaultAuth.effective_vault_url = _normalize_vault_url(env)
        os.environ["VAULT_TOKEN"] = token
        os.environ["VAULT_ADDR"] = env
        log.info("Got Vault Token via Okta login.")
        if "vault-superuser" not in username:
            self.update_vault_token(env, token)
        return self.client

    def __new__(cls):
        if not isinstance(cls._instance, cls):
            cls._instance = object.__new__(cls)
        return cls._instance
