"""Log fixed event categories only. No file names, exception messages or user content."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from PySide6.QtCore import QStandardPaths


def configure():
    target = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    log = logging.getLogger("nesty")
    log.propagate = False
    try:
        target.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(target/"events.log", maxBytes=64000, backupCount=1, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    log.addHandler(handler)
    original = sys.excepthook
    def report(kind, value, stack):
        log.error("uncaught %s", kind.__name__ if kind.__module__ == "builtins" else "application")
        if not getattr(sys, "frozen", False):
            original(kind, value, stack)
    sys.excepthook = report


def event(name):
    if name in {"input-device", "voice-model", "voice-output", "document", "progress"}:
        logging.getLogger("nesty").warning(name)
