"""Exercise the actual CLI under deletion, relocation and name mutations."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from test_taxontoy import ROOT, fixture_graphs, minimal_table, require_onto

from taxolib import load_cli_args

cli_args = load_cli_args()
xprobe = cli_args.load_vendored("taxontoy_xprobe", ROOT / "tests/xprobe.py")


class OntoRelocationTests(unittest.TestCase):
    def test_cli_rejects_old_layout_dependency(self):
        onto = Path(require_onto())
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            for name in ("taxontoy.py", "taxolib/__init__.py", "taxolib/onto_path.py",
                         "taxolib/checkout-roots.json"):
                dest = stage / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, dest)
            # 📜 The table reader (Ironmate's json_structure and its TOON codec) and cli_args ship under vendor/.
            shutil.copytree(ROOT / "vendor", stage / "vendor", ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("__init__.py", "knowledgegraph.py", "graph_algorithms.py", "ontology.py"):
                dest = stage / "ONTO/ontolib" / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(onto / "ontolib" / name, dest)
            shutil.copyfile(onto / "onto.py", stage / "ONTO/onto.py")
            legacy = ["ONTO/" + name for name in ("knowledgegraph.py", "ontology.py", "typed_graph.py")]
            # Legacy files exist only in the test baseline. Never ship them.
            for name in legacy:
                original = stage / "ONTO/onto.py" if name.endswith("/typed_graph.py") else stage / "ONTO/ontolib" / Path(name).name
                shutil.copyfile(original, stage / name)
            (stage / "table.json").write_text(json.dumps(minimal_table()), encoding="utf-8")
            args = ["coverage", "table.json", "--onto-root", "ONTO", "--json"]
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
                for command in (args, ["structure", "structure.json", "--onto-root", "ONTO"]):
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
            rename = {"taxontoy.py": {"_load_onto_module": "_probe_onto_module"}}
            moved = dict(layout, **{"taxontoy.py": "probe_taxontoy.py"})
            reports = xprobe.relocation_probe_batch(stage, [
                {"files": layout, "delete_files": legacy},
                {"files": layout, "python_renames": rename},
                {"files": moved, "python_renames": rename},
            ], observe=observe)
            self.assertEqual([report["baseline_reused"] for report in reports],
                             [False, True, True])
            result = reports[0]
            self.assertEqual(result["status"], "pass", result)
            self.assertEqual(result["baseline_sha256"], result["candidate_sha256"])
            self.assertTrue(result["candidate_attempted"])
            self.assertEqual(result["mutation_plan"]["files_removed"], 3)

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
            call = b'_load_onto_module(root, "ontology", ("violations",))'
            dynamic = b'globals()["_load_onto_module"](root, "ontology", ("violations",))'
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
                    python_renames={"taxontoy.py": {"_load_onto_module": "__debug__"}})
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
                        python_deletions={"taxontoy.py": ["_load_onto_module"]})
                self.assertEqual(calls, [])
                self.assertEqual(launcher.read_bytes(), invalid)
            finally:
                launcher.write_bytes(source)

            # The old layout by itself must not be accepted.
            result = xprobe.relocation_probe(stage, layout, observe=observe,
                                      delete_files=["ONTO/ontolib/knowledgegraph.py"])
            self.assertEqual(result["status"], "deletion_failed", result)
            result = xprobe.relocation_probe(stage, layout, observe=observe,
                                      delete_files=["ONTO/ontolib/graph_algorithms.py"])
            self.assertEqual(result["status"], "deletion_failed", result)
            # Reintroduce the former marker and import in the temporary resolver only.
            resolver = stage / "taxolib/onto_path.py"
            original = resolver.read_text(encoding="utf-8")
            mutant = original.replace('ONTO_MARKER = "ontolib/knowledgegraph.py"',
                                      'ONTO_MARKER = "knowledgegraph.py"').replace(
                'ONTO_MODULES = ("ontolib.knowledgegraph",)', 'ONTO_MODULES = ("knowledgegraph",)')
            self.assertNotEqual(original, mutant)
            resolver.write_text(mutant, encoding="utf-8")
            report = xprobe.relocation_probe(stage, layout, observe=observe, delete_files=legacy)
            self.assertEqual(report["status"], "deletion_failed", report)
            self.assertTrue(report["candidate_attempted"])
