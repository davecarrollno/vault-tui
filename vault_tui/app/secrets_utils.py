"""Secret payload helpers (non-UI)."""

import json


def extract_keyfile_payload(secret_json: str) -> str:
    """Return keyfile field from JSON secret body, or empty string."""
    outer = json.loads(secret_json)
    return outer.get("keyfile", "")
