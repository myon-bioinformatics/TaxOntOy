"""Exercise the actual CLI under deletion, relocation and name mutations."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from test_taxontoy import ROOT, fixture_graphs, minimal_table

from taxolib import load_cli_args

cli_args = load_cli_args()
xprobe = cli_args.load_vendored("taxontoy_xprobe", ROOT / "tests/xprobe.py")


class OntoRelocationTests(unittest.TestCase):
    def test_cli_runs_on_its_shipped_copies_and_ignores_a_checkout_beside_it(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            shutil.copyfile(ROOT / "taxontoy.py", stage / "taxontoy.py")
            # 📦 taxolib/ carries ONTO's graph procedures (pinned in vendor.lock.json); the table reader and cli_args ship under vendor/.
            for name in ("taxolib", "vendor"):
                shutil.copytree(ROOT / name, stage / name, ignore=shutil.ignore_patterns("__pycache__"))
            # A checkout of the former layout beside the program. Nothing may read it: every file would fail on import.
            decoy = ["ONTO/onto.py", "ONTO/ontolib/__init__.py", "ONTO/ontolib/knowledgegraph.py",
                     "ONTO/ontolib/graph_algorithms.py", "ONTO/ontolib/ontology.py"]
            for name in decoy:
                dest = stage / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text("raise RuntimeError('a checkout beside the program was read')\n", encoding="utf-8")
            (stage / "table.json").write_text(json.dumps(minimal_table()), encoding="utf-8")
            args = ["coverage", "table.json", "--json"]
            for wave, graph in fixture_graphs().items():
                name = wave + ".json"
                (stage / name).write_text(json.dumps(graph), encoding="utf-8")
                args.extend(["--graph", wave + "=" + name])
            (stage / "structure.json").write_text(json.dumps({
                "schema": "structure-graph/1", "nodes": [{"id": "m", "type": "Model"}], "edges": []
            }), encoding="utf-8")
            names = sorted(p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file())
            layout = {name: name for name in names}

            def observe(workspace, placements):
                env = cli_args.build_env({
                    **{key: os.environ[key] for key in ("SystemRoot", "WINDIR")
                       if key in os.environ},
                    "TMP": str(workspace), "TEMP": str(workspace), "TMPDIR": str(workspace),
                }, inherit=False)
                results = []
                for command in (args, ["structure", "structure.json"]):
                    result = cli_args.run_command_bytes(cli_args.Command([
                        sys.executable, "-E", "-s", "-S", "-B", "-X", "utf8",
                        str(placements["taxontoy.py"]), *command]), cwd=workspace, env=env,
                        timeout=30, max_output_bytes=1_000_000)
                    self.assertTrue(json.loads(result.stdout)["ok"])
                    results.append(result.stdout)
                return b"\n".join(results)

            # The three positive mutations start from exactly the same staged
            # bytes and deterministic CLI observer. Reuse only their clean
            # baseline; each candidate still gets its own workspace and calls.
            launcher = stage / "taxontoy.py"
            source = launcher.read_bytes()
            rename = {"taxontoy.py": {"_graph_algorithms": "_probe_graph_algorithms"}}
            moved = dict(layout, **{"taxontoy.py": "probe_taxontoy.py"})
            reports = xprobe.relocation_probe_batch(stage, [
                {"files": layout, "delete_files": decoy},
                {"files": layout, "python_renames": rename},
                {"files": moved, "python_renames": rename},
            ], observe=observe)
            self.assertEqual([report["baseline_reused"] for report in reports],
                             [False, True, True])
            # The checkout beside the program can disappear: the report is byte-identical.
            result = reports[0]
            self.assertEqual(result["status"], "pass", result)
            self.assertEqual(result["baseline_sha256"], result["candidate_sha256"])
            self.assertTrue(result["candidate_attempted"])
            self.assertEqual(result["mutation_plan"]["files_removed"], len(decoy))

            # The public CLI and its JSON are unchanged by an internal name
            # mutation, even when the launcher itself changes file name.
            for report, paths in zip(reports[1:], (0, 1), strict=True):
                with self.subTest(relative_paths_changed=paths):
                    self.assertEqual(report["status"], "pass", report)
                    self.assertTrue(report["candidate_attempted"])
                    self.assertEqual(report["baseline_sha256"], result["baseline_sha256"])
                    self.assertEqual(report["baseline_sha256"], report["relocated_sha256"])
                    self.assertEqual(report["mutation_plan"]["contents_changed"], 1)
                    self.assertEqual(report["mutation_plan"]["relative_paths_changed"], paths)
                    self.assertEqual(launcher.read_bytes(), source)

            # Inject a realistic dynamic lookup at one actual CLI call site.
            # The baseline still works; the name mutation leaves the string
            # intact, and the structure command must then fail.
            call = b"_graph_algorithms().topological_order(hierarchy)"
            dynamic = b'globals()["_graph_algorithms"]().topological_order(hierarchy)'
            self.assertEqual(source.count(call), 1)
            try:
                launcher.write_bytes(source.replace(call, dynamic))
                injected = xprobe.relocation_probe(stage, layout, observe=observe,
                                                       python_renames=rename)
                self.assertTrue(injected["candidate_attempted"], injected)
                self.assertEqual(injected["baseline_sha256"], result["baseline_sha256"])
                self.assertEqual(injected["status"], "relocated_failed", injected)
                self.assertEqual(injected["mutation_plan"]["contents_changed"], 1)
            finally:
                launcher.write_bytes(source)
            self.assertEqual(launcher.read_bytes(), source)

            # A compiler-invalid source or rename candidate is a plan error,
            # not observed coupling. No baseline or candidate may execute.
            calls = []
            def unexpected(*args):
                calls.append(args)
                return b"unexpected"

            with self.assertRaisesRegex(ValueError, "rename candidate does not compile"):
                xprobe.relocation_probe(
                    stage, layout, observe=unexpected,
                    python_renames={"taxontoy.py": {"_graph_algorithms": "__debug__"}})
            self.assertEqual(calls, [])
            self.assertEqual(launcher.read_bytes(), source)
            invalid = source + b"\nreturn 1\n"
            try:
                launcher.write_bytes(invalid)
                with self.assertRaisesRegex(ValueError, "rename source does not compile"):
                    xprobe.relocation_probe(stage, layout, observe=unexpected,
                                             python_renames=rename)
                # A deletion plan must reject the same invalid real launcher
                # even when the observer would never import the source.
                with self.assertRaisesRegex(ValueError, "deletion source does not compile"):
                    xprobe.relocation_probe(
                        stage, layout, observe=unexpected,
                        python_deletions={"taxontoy.py": ["_graph_algorithms"]})
                self.assertEqual(calls, [])
                self.assertEqual(launcher.read_bytes(), invalid)
            finally:
                launcher.write_bytes(source)

            # 📦 The shipped copies are what runs: without either one the CLI fails, checkout beside it or not.
            for shipped in ("taxolib/graph_algorithms.py", "taxolib/ontology.py"):
                with self.subTest(shipped=shipped):
                    report = xprobe.relocation_probe(stage, layout, observe=observe, delete_files=[shipped])
                    self.assertEqual(report["status"], "deletion_failed", report)
                    self.assertTrue(report["candidate_attempted"])


if __name__ == "__main__":
    unittest.main()
