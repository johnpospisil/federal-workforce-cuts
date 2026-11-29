"""Project paths."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
REFERENCE = DATA / "reference"
FIGURES = ROOT / "figures"
APP = ROOT / "app"

for p in (RAW, PROCESSED, REFERENCE, FIGURES):
    p.mkdir(parents=True, exist_ok=True)
