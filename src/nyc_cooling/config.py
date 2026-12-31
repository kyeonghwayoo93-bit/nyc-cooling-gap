"""Paths and constants shared by every step."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"        # downloads, not committed
CACHE = ROOT / "build"             # rebuildable intermediates, not committed
RESULTS = ROOT / "results"         # small tables behind every published number
FIGURES = ROOT / "figures"

# The model audit needs the files of the original student challenge. They are not mine to share,
# so they stay outside the repository. Point this variable at a folder that holds them.
CHALLENGE_DIR = Path(os.environ.get("NYC_COOLING_CHALLENGE_DIR", ROOT / "data" / "challenge"))

USER_AGENT = "nyc-cooling-gap (public data download)"


def ensure_folders() -> None:
    for folder in (RAW, CACHE, RESULTS, FIGURES):
        folder.mkdir(parents=True, exist_ok=True)
