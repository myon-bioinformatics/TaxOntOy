"""Regressions for crediting CLI traces from copied checkouts."""
import subprocess
import shutil
import tempfile
import unittest
from pathlib import Path

import branchcov
from branch_trace import read_trace, static_arcs


class CopiedTraceTests(unittest.TestCase):
    def test_only_unmodified_copies_can_contribute(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder, "onto_path.py")
            shutil.copyfile(branchcov.ROOT / dest.name, dest)
            trace = branchcov.collector(dest.parent)
            self.assertIn(str(dest), trace.lines)
            dest.write_text("pass\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "modified copy"):
                branchcov.collector(dest.parent)

    def test_both_outcomes_in_fresh_cli_process(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder, "probe.py")
            report = Path(folder, "trace.json")
            script.write_text(
                "from pathlib import Path\n"
                "import onto_path\n"
                "onto_path._dir_if_marked(Path(__file__).parent, 'missing')\n"
                "onto_path._dir_if_marked(Path(__file__).parent, 'probe.py')\n",
                encoding="utf-8",
            )
            source = branchcov.ROOT / "onto_path.py"
            shutil.copyfile(source, script.parent / source.name)
            subprocess.run(branchcov.command(script, report, []), check=True)
            _, seen = read_trace(report)[str(source)]
            code = compile(source.read_text(encoding="utf-8"), str(source), "exec")
            expected = {arc for arc in static_arcs(code) if arc[0].endswith(":_dir_if_marked")}
            self.assertEqual(len(expected), 2)
            self.assertEqual(seen & expected, expected)
