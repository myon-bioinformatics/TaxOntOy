"""Sub-feature modules for TaxOntOy."""

import runpy
import sys
from pathlib import Path
from threading import RLock

_ROOT = Path(__file__).resolve().parents[1]
_CLI_LOCK = RLock()


def shipped(relative):
    """📦 A file this repository ships: beside the program in a checkout, under share/taxontoy/ of an installed distribution."""
    beside = _ROOT / relative
    return beside if beside.exists() else Path(sys.prefix) / "share/taxontoy" / relative


def load_cli_args():
    """vendor/cli_args.py as "taxontoy_cli_args", loaded and source-checked by its own load_vendored."""
    source = shipped("vendor/cli_args.py")
    with _CLI_LOCK:  # threads making the first call together wait for one complete load
        load = getattr(sys.modules.get("taxontoy_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
        return load("taxontoy_cli_args", source)
