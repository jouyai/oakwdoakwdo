"""Informative logging setup for the Kodein bot.

Provides colored, aligned console output plus a rotating file log so you can
trace exactly where a bug or error happened. No external dependencies — uses
ANSI colors (supported by Windows 10+ terminals, Windows Terminal, VS Code).

Console line format:
  HH:MM:SS  LEVEL  logger.name  message  (file.py:line)

A full timestamped copy (with tracebacks) is written to data/logs/kodein.log.
"""
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

# --------------------------------------------------------------------------- #
# ANSI colors
# --------------------------------------------------------------------------- #
_RESET = "\033[0m"
_DIM = "\033[2m"
_BOLD = "\033[1m"

_LEVEL_COLORS = {
    "DEBUG": "\033[36m",     # cyan
    "INFO": "\033[32m",      # green
    "WARNING": "\033[33m",   # yellow
    "ERROR": "\033[31m",     # red
    "CRITICAL": "\033[41m\033[97m",  # white on red
}


def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    if sys.platform == "win32":
        # Enable ANSI on modern Windows consoles.
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004 on the output handle
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return hasattr(sys.stderr, "isatty") and sys.stderr.isatty()


class ColorFormatter(logging.Formatter):
    """Console formatter with colors and a compact, aligned layout."""

    def __init__(self, use_color: bool):
        super().__init__()
        self.use_color = use_color

    def format(self, record: logging.LogRecord) -> str:
        ts = self.formatTime(record, "%H:%M:%S")
        level = record.levelname
        name = record.name
        msg = record.getMessage()
        location = f"{record.filename}:{record.lineno}"

        if self.use_color:
            color = _LEVEL_COLORS.get(level, "")
            level_str = f"{color}{level:<8}{_RESET}"
            ts_str = f"{_DIM}{ts}{_RESET}"
            name_str = f"\033[34m{name}{_RESET}"  # blue
            loc_str = f"{_DIM}({location}){_RESET}"
        else:
            level_str = f"{level:<8}"
            ts_str = ts
            name_str = name
            loc_str = f"({location})"

        line = f"{ts_str}  {level_str}  {name_str}  {msg}  {loc_str}"

        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        if record.stack_info:
            line += "\n" + self.formatStack(record.stack_info)
        return line


def setup_logging(level: int = logging.INFO, log_dir: str | None = None) -> None:
    """Configure root logging with a colored console handler and a rotating file.

    Safe to call once at startup. Quiets noisy third-party loggers.
    """
    root = logging.getLogger()
    root.setLevel(level)
    # Remove any pre-existing handlers (e.g. from logging.basicConfig).
    for h in list(root.handlers):
        root.removeHandler(h)

    # Console handler (stderr) with colors.
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(level)
    console.setFormatter(ColorFormatter(_supports_color()))
    root.addHandler(console)

    # Rotating file handler (plain text, always uncolored, includes tracebacks).
    if log_dir is None:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        log_dir = os.path.join(project_root, "data", "logs")
    os.makedirs(log_dir, exist_ok=True)
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "kodein.log"),
        maxBytes=2_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s "
            "| %(filename)s:%(lineno)d",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(file_handler)

    # Quiet noisy third-party loggers; httpx logs every HTTP response at INFO
    # (including harmless 400s), telegram/httpcore are verbose at DEBUG.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("telegram.ext.Application").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
