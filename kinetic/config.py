"""Paths and app-wide constants.

Resources (exercise data, fonts) live next to the code, or inside the
PyInstaller bundle when frozen. User data (the SQLite database) lives in the
OS user-data directory so it survives app updates and works from a read-only
install location.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "Kinetic"
APP_TAGLINE = "Your first hundred workouts, coached."


def resource_root() -> Path:
    frozen = getattr(sys, "_MEIPASS", None)
    return Path(frozen) if frozen else Path(__file__).resolve().parent.parent


ROOT = resource_root()
DATA_DIR = ROOT / "data"


def hosted_demo() -> bool:
    """True on Streamlit Community Cloud (which runs apps from /mount/src), or when KINETIC_DEMO is set."""
    return bool(os.environ.get("KINETIC_DEMO")) or ROOT.as_posix().startswith("/mount/src")


def user_dir() -> Path:
    if hosted_demo():  # one process serves every visitor: give each browser session its own throwaway database
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        ctx = get_script_run_ctx()
        path = Path(tempfile.gettempdir()) / "kinetic-demo" / (ctx.session_id if ctx else "none")
        path.mkdir(parents=True, exist_ok=True)
        return path
    path = Path(os.environ.get("KINETIC_HOME") or user_data_dir(APP_NAME, appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return user_dir() / "kinetic.db"
