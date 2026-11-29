"""Cached HTTP downloads. Every raw file is stored once under data/raw/<source>/."""
from __future__ import annotations

import time
from pathlib import Path

import requests

from fcl.paths import RAW

HEADERS = {"User-Agent": "fcl-research/0.1 (open-data analysis script)"}


def fetch(url: str, source: str, name: str, *, refresh: bool = False,
          retries: int = 3, timeout: int = 120, **kw) -> Path:
    """Download url to data/raw/<source>/<name> unless already cached."""
    out = RAW / source / name
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.stat().st_size > 0 and not refresh:
        return out
    last = None
    for i in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout, **kw)
            if r.status_code == 404:
                raise FileNotFoundError(url)
            r.raise_for_status()
            out.write_bytes(r.content)
            return out
        except FileNotFoundError:
            raise
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed {url}: {last}")


def env_value(name: str) -> str | None:
    """Read a credential from the environment or the project .env file (never logged)."""
    import os

    from fcl.paths import ROOT
    if os.environ.get(name):
        return os.environ[name]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith(f"{name}="):
                return line.split("=", 1)[1].strip().strip('"\'') or None
    return None
