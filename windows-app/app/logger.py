import logging
from logging.handlers import RotatingFileHandler

from .store import LOG_DIR, ensure_dirs

_logger = None


def get_logger():
    global _logger
    if _logger is None:
        ensure_dirs()
        _logger = logging.getLogger("spark")
        _logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        fh = RotatingFileHandler(
            LOG_DIR / "app.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
        fh.setFormatter(fmt)
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        _logger.addHandler(fh)
        _logger.addHandler(sh)
    return _logger


def tail_lines(n=200):
    p = LOG_DIR / "app.log"
    if not p.exists():
        return []
    try:
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
        return [line.rstrip("\n") for line in lines[-n:]]
    except Exception:
        return []
