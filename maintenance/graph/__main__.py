"""Validate each evidence graph dataset against the canonical records."""
import argparse
import json
from pathlib import Path

from . import validate


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, default=Path(__file__).resolve().parents[2], nargs="?")
    print(json.dumps(validate(cli.parse_args().root), sort_keys=True))
