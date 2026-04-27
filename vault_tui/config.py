"""Application constants and paths."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from vault_tui.logger import log


def _exit_config_error(msg: str) -> None:
    """Log and print to stderr so failures are visible when the log is file-only."""
    log.error(msg)
    print(msg, file=sys.stderr)
    raise SystemExit(1)

# Package directory (for help.txt and resources)
PACKAGE_DIR = Path(__file__).resolve().parent

# Used only when deployment JSON omits "export_dir"
_DEFAULT_EXPORT_DIR = Path("/tmp/vault-tui")


def _is_valid_url(env: str) -> bool:
    return isinstance(env, str) and env.startswith("https://")


def _parse_deployment_config(data: dict) -> tuple[list[str], list[str], str, Path]:
    mounts = data.get("mounts")
    if not isinstance(mounts, list) or not mounts:
        raise ValueError("'mounts' must be a non-empty array of strings")
    if not all(isinstance(m, str) and m.strip() for m in mounts):
        raise ValueError("each entry in 'mounts' must be a non-empty string")

    environments = data.get("environments")
    if not isinstance(environments, list) or not environments:
        raise ValueError("'environments' must be a non-empty array of strings")
    if not all(_is_valid_url(e) for e in environments):
        raise ValueError("each entry in 'environments' must be an https:// URL string")

    default_mount = data.get("default_mount")
    if default_mount is None:
        default_mount = mounts[0]
    elif default_mount not in mounts:
        raise ValueError(
            f"default_mount {default_mount!r} must be one of the strings in 'mounts'"
        )

    export_dir = data.get("export_dir")
    if export_dir is None:
        export_path = _DEFAULT_EXPORT_DIR
    elif isinstance(export_dir, str) and export_dir.strip():
        export_path = Path(export_dir)
    else:
        raise ValueError("'export_dir' must be omitted or a non-empty string")

    return (mounts, environments, default_mount, export_path)


def _load_deployment_config() -> tuple[list[str], list[str], str, Path]:
    path_str = os.environ.get("VAULT_TUI_CONFIG")
    if not path_str or not path_str.strip():
        _exit_config_error(
            "VAULT_TUI_CONFIG is not set. Set it to the absolute path of your "
            "deployment config JSON (for example the config.json beside docker-compose.yml)."
        )

    path = Path(path_str).expanduser()
    if not path.is_file():
        _exit_config_error(f"deployment config file not found or not a file: {path}")

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        _exit_config_error(f"deployment config: cannot read {path}: {e}")

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        _exit_config_error(f"deployment config: invalid JSON in {path}: {e}")

    if not isinstance(data, dict):
        _exit_config_error("deployment config: root JSON value must be an object")

    try:
        return _parse_deployment_config(data)
    except ValueError as e:
        _exit_config_error(f"deployment config: {e}")


MOUNTS, ENVS, DEFAULT_MOUNT, EXPORT_DIR = _load_deployment_config()

# Tokens (.env) and configure UI cache (config.json). Set VAULT_TUI_STATE_DIR for Docker
# when the volume is mounted outside the process cwd (e.g. /.vault).
VAULT_STATE_DIR = Path(os.environ.get("VAULT_TUI_STATE_DIR", ".vault")).expanduser()
CONFIG_FILE = str(VAULT_STATE_DIR / "config.json")
VAULT_ENV_FILE = str(VAULT_STATE_DIR / ".env")
