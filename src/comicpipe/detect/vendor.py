from __future__ import annotations

import os
from pathlib import Path


def kumiko_dir() -> Path:
    """Locate the vendored Kumiko checkout. Override with KUMIKO_DIR."""
    env = os.environ.get("KUMIKO_DIR")
    if env:
        return Path(env)
    cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(cache) if cache else Path.home() / ".cache"
    return base / "comicpipe" / "kumiko"


def kumiko_cli() -> Path:
    cli = kumiko_dir() / "kumiko"
    if not cli.exists():
        raise FileNotFoundError(
            f"Kumiko not found at {cli}. Clone it: "
            f"git clone --depth 1 https://github.com/njean42/kumiko.git {kumiko_dir()}"
        )
    return cli
