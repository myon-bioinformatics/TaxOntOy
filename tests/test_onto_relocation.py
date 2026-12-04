"""Exercise the actual CLI after deleting obsolete ONTO paths in xprobe snapshots."""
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
            for name in ("__init__.py", "knowledgegraph.py", "ontology.py", "typed_graph.py"):
                dest = stage / "ONTO/ontolib" / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(onto / "ontolib" / name, dest)
            legacy = ["ONTO/" + name for name in ("knowledgegraph.py", "ontology.py", "typed_graph.py")]
            # Legacy files exist only in the test baseline. Never ship them.
            for name in legacy:
                shutil.copyfile(stage / "ONTO/ontolib" / Path(name).name, stage / name)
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
                env = {k: v for k, v in os.environ.items() if k not in
                       ("ONTO_ROOT", "ONTO_CHECKOUT", "PYTHONPATH", "PYTHONHOME")}
                results = []
                for command in (args, ["structure", "structure.json", "--onto-root", "ONTO"]):
                    result = cli_args.run_command_bytes(cli_args.Command([
                        sys.executable, "-E", "-s", "-S",
                        str(placements["taxontoy.py"]), *command]), cwd=workspace, env=env,
                        timeout=30)
                    self.assertTrue(json.loads(result.stdout)["ok"])
                    results.append(result.stdout)
                return b"\n".join(results)

            result = xprobe.relocation_probe(stage, layout, observe=observe, delete_files=legacy)
            self.assertEqual(result["status"], "pass", result)
            self.assertEqual(result["baseline_sha256"], result["candidate_sha256"])
            self.assertTrue(result["candidate_attempted"])
            self.assertEqual(result["mutation_plan"]["files_removed"], 3)

            # The old layout by itself must not be accepted.
            result = xprobe.relocation_probe(stage, layout, observe=observe,
                                      delete_files=["ONTO/ontolib/knowledgegraph.py"])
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
