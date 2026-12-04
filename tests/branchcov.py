"""Measure TaxOntOy and its CLI copies with the shared CPython tracer."""
import json
import runpy
import sys
from pathlib import Path

from branch_trace import BranchTrace

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("taxontoy.py", "taxolib/onto_path.py", "conftest.py")

def collector(root):
    root = Path(root).resolve()
    targets = [root / name for name in SOURCES if (root / name).is_file()]
    if root != ROOT:
        for target in targets:
            rel = target.relative_to(root)
            if target.read_bytes() != (ROOT / rel).read_bytes():
                raise ValueError(f"cannot credit a modified copy of {rel.as_posix()}")
    return BranchTrace(targets)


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
    # Only the parent launches commands. A traced child must not preload the
    # original package when it is executing a copied checkout.
    from taxolib import load_cli_args

    cli_args = load_cli_args()

    def command(script, dest, args):
        return cli_args.Command((sys.executable, "-S", __file__, str(script), str(dest), *args))

    trace = collector(ROOT)
    trace.start()
