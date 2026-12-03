"""Measure TaxOntOy and its CLI copies with the shared CPython tracer."""
import importlib.util
import json
import runpy
import sys
from pathlib import Path

from branch_trace import BranchTrace

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("taxontoy.py", "taxolib/onto_path.py", "conftest.py")

# Load the exact enrolled single-file provider without a shared top-level vendor package.
_spec = importlib.util.spec_from_file_location("taxontoy_cli_args", ROOT / "vendor/cli_args.py")
_cli_args = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _cli_args
_spec.loader.exec_module(_cli_args)
Command, run_command = _cli_args.Command, _cli_args.run_command


def collector(root):
    root = Path(root).resolve()
    targets = [root / name for name in SOURCES if (root / name).is_file()]
    if root != ROOT:
        for target in targets:
            rel = target.relative_to(root)
            if target.read_bytes() != (ROOT / rel).read_bytes():
                raise ValueError(f"cannot credit a modified copy of {rel.as_posix()}")
    return BranchTrace(targets)


def command(script, dest, args):
    return Command((sys.executable, "-S", __file__, str(script), str(dest), *args))


if __name__ == "__main__":
    script, dest, *args = sys.argv[1:]
    root = Path(script).resolve().parent
    trace = collector(root)
    sys.path[0] = str(root)
    sys.argv = [script, *args]
    trace.start()
    try:
        runpy.run_path(script, run_name="__main__")
    finally:
        trace.stop()
        report = {str(ROOT / Path(path).relative_to(root)): (sorted(lines), sorted(trace.arcs[path]))
                  for path, lines in trace.lines.items()}
        Path(dest).write_text(json.dumps(report), encoding="utf-8")
else:
    trace = collector(ROOT)
    trace.start()
