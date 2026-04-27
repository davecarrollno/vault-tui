"""Domain exceptions."""


class AuthError(Exception):
    """Custom auth errors."""


class ConfigError(Exception):
    """Configuration validation errors."""


# Sentinel from KV get_secret_list when the mount is missing or not a KV engine (not user data).
MOUNT_NOT_FOUND = "MountNotFound"
