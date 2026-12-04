"""Regressions for crediting CLI traces from copied checkouts."""
import shutil
import tempfile
import unittest
from pathlib import Path

import branchcov
from branch_trace import read_trace, static_arcs


class CopiedTraceTests(unittest.TestCase):
    def test_only_unmodified_copies_can_contribute(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder, "taxolib", "onto_path.py")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(branchcov.ROOT / "taxolib" / "onto_path.py", dest)
            trace = branchcov.collector(Path(folder))
            self.assertIn(str(dest), trace.lines)
            dest.write_text("pass\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "modified copy"):
                branchcov.collector(Path(folder))

    def test_both_outcomes_in_fresh_cli_process(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder, "probe.py")
            report = Path(folder, "trace.json")
            script.write_text(
                "from pathlib import Path\n"
                "from taxolib import onto_path\n"
                "onto_path._dir_if_marked(Path(__file__).parent, 'missing')\n"
                "onto_path._dir_if_marked(Path(__file__).parent, 'probe.py')\n",
                encoding="utf-8",
            )
            pkg = Path(folder, "taxolib")
            pkg.mkdir()
            shutil.copyfile(branchcov.ROOT / "taxolib" / "__init__.py", pkg / "__init__.py")
            source = branchcov.ROOT / "taxolib" / "onto_path.py"
            shutil.copyfile(source, pkg / source.name)
            shutil.copyfile(source.with_name("checkout-roots.json"), pkg / "checkout-roots.json")
            result = branchcov.cli_args.run_command(branchcov.command(script, report, []))
            self.assertEqual(result.returncode, 0, result.stderr)
            _, seen = read_trace(report)[str(source)]
            code = compile(source.read_text(encoding="utf-8"), str(source), "exec")
            expected = {arc for arc in static_arcs(code) if arc[0].endswith(":_dir_if_marked")}
            self.assertEqual(len(expected), 2)
            self.assertEqual(seen & expected, expected)
