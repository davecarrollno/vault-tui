"""logging module for vault-tui"""

import logging
from pathlib import Path

# Under Docker, /tmp/vault-tui is bind-mounted from the host (see docker-compose.yml).
LOGFILE = "/tmp/vault-tui/vault-tui.log"
Path(LOGFILE).parent.mkdir(parents=True, exist_ok=True)

log = logging.getLogger("vault-tui")
loglevel = logging.getLevelName("INFO")
log.setLevel(loglevel)
fh = logging.FileHandler(LOGFILE, "a+")
formatter = logging.Formatter(
    "%(asctime)s: %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
)
fh.setFormatter(formatter)
log.addHandler(fh)
keep_fds = [fh.stream.fileno()]
