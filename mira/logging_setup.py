"""Logging: a rotating log file that records what Mira did, never secrets."""

import logging
from logging.handlers import RotatingFileHandler

from . import config

NOISY_LIBRARIES = ("httpx", "httpcore", "urllib3", "google", "chromadb", "openai")


def setup_logging(level=logging.INFO):
    root = logging.getLogger()

    if getattr(root, "_mira_configured", False):
        return

    handler = RotatingFileHandler(
        config.LOG_FILE, maxBytes=500_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )

    root.setLevel(level)
    root.addHandler(handler)
    root._mira_configured = True

    # Libraries can log full request details, so keep them quiet.
    for name in NOISY_LIBRARIES:
        logging.getLogger(name).setLevel(logging.WARNING)
