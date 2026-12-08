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
            self.assertEqual(set(branchcov.SOURCES), {"taxontoy.py", "conftest.py"})
            dest = Path(folder, "taxontoy.py")
            shutil.copyfile(branchcov.ROOT / "taxontoy.py", dest)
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
                "import taxontoy\n"
                "assert not taxontoy._is_v3(None)\n"
                "assert not taxontoy._is_v3({'schema': taxontoy.SCHEMA_V2})\n"
                "assert taxontoy._is_v3({'schema': taxontoy.SCHEMA_ID})\n",
                encoding="utf-8",
            )
            pkg = Path(folder, "taxolib")
            pkg.mkdir()
            shutil.copyfile(branchcov.ROOT / "taxolib" / "__init__.py", pkg / "__init__.py")
            resolver = branchcov.ROOT / "taxolib" / "onto_path.py"
            shutil.copyfile(resolver, pkg / resolver.name)
            shutil.copyfile(resolver.with_name("checkout-roots.json"), pkg / "checkout-roots.json")
            source = branchcov.ROOT / "taxontoy.py"
            shutil.copyfile(source, Path(folder) / source.name)
            result = branchcov.cli_args.run_command(branchcov.command(script, report, []))
            self.assertEqual(result.returncode, 0, result.stderr)
            _, seen = read_trace(report)[str(source)]
            code = compile(source.read_text(encoding="utf-8"), str(source), "exec")
            expected = {arc for arc in static_arcs(code) if arc[0].endswith(":_is_v3")}
            self.assertTrue(expected, "the native test function must contain a branch")
            self.assertEqual(seen & expected, expected)
