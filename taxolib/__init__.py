"""Sub-feature modules for TaxOntOy."""

import csv
import io
import runpy
import sys
from functools import cache
from importlib import metadata
from pathlib import Path
from threading import RLock

_ROOT = Path(__file__).resolve().parents[1]
_CLI_LOCK = RLock()


@cache
def _shipped_root():
    # A wheel's RECORD binds its data to this installation, not to whichever
    # sibling or sys.prefix happens to contain a file with the same name.
    for dist in metadata.distributions(name="taxontoy", path=[str(_ROOT)]):
        record = dist.read_text("RECORD")
        if record is None:  # source checkout, including egg-info
            continue
        # Distribution.files can omit physically missing files; retain the
        # declaration even when an asset has been removed.
        files = [Path(row[0]) for row in csv.reader(io.StringIO(record)) if row]
        if Path("taxontoy.py") not in files:
            continue
        for file in files:
            if file.parts[-3:] == ("share", "taxontoy", "otl-relations.toon"):
                return dist.locate_file(file).parent.resolve()
        raise FileNotFoundError("taxontoy distribution lacks its bundled table record")
    return _ROOT


def shipped(relative):
    """📦 Resolve every bundled file from one checkout or installed distribution, without per-file fallback."""
    return _shipped_root() / relative


def load_cli_args():
    """vendor/cli_args.py as "taxontoy_cli_args", loaded and source-checked by its own load_vendored."""
    source = shipped("vendor/cli_args.py")
    with _CLI_LOCK:  # threads making the first call together wait for one complete load
        load = getattr(sys.modules.get("taxontoy_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
        return load("taxontoy_cli_args", source)
