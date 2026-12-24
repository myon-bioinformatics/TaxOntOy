"""Resolution order for ONTO; shared resolver regressions live in ONTO.

Inference layouts are temporary directories. Nothing here reads a real sibling checkout.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import branchcov

from taxolib import onto_path
from test_taxontoy import (
    ROOT,
    _COVER_DIR,
    fixture_graphs,
    minimal_table,
    run,
    write_json,
)

MARKER = "ontolib/knowledgegraph.py"
ALGORITHMS = "ontolib/graph_algorithms.py"
MODULE = "ontolib.knowledgegraph"
STUB = (
    "def relation_cycles(edges):\n"
    "    return []\n"
    "def topological_order(edges):\n"
    "    return {'cycle': None}\n"
)


@contextmanager
def _cleared_roots():
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop(onto_path.ONTO_ENV, None)
        os.environ.pop("ONTO_CHECKOUT", None)
        yield


def _touch(path, text="marker\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.name == "knowledgegraph.py" and path.parent.name == "ontolib":
        (path.parent / "__init__.py").touch()
        # The resolver marker and the algorithm provider are independent files.
        path.touch()
        (path.parent / "graph_algorithms.py").write_text(text, encoding="utf-8")
    else:
        path.write_text(text, encoding="utf-8")
    return path


def _run_script(script, args, *, cwd, env):
    dest = _COVER_DIR / f"{len(list(_COVER_DIR.iterdir()))}.txt"
    return branchcov.cli_args.run_command(
        branchcov.command(script, dest, args), cwd=cwd, encoding="utf-8", env=env,
    )


def _cleared_env():
    env = os.environ.copy()
    for key in (
        "ONTO_ROOT", "ONTO_CHECKOUT", "PYTHONPATH", "TAXONTOY_TABLE",
        "TAXONTOY_GRAPH", "TAXONTOY_MANIFEST", "TAXONTOY_PIN_AUDIT", "TAXONTOY_REPO",
    ):
        env.pop(key, None)
    return env


def _forget_onto_module():
    sys.modules.pop(MODULE, None)
    sys.modules.pop("ontolib.graph_algorithms", None)
    sys.modules.pop("ontolib", None)


class LayoutTests(unittest.TestCase):
    def test_locked_internal_checkout_wiring_and_local_profile(self):
        import hashlib
        lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))
        entry = next(row for row in lock["files"] if row["destination"] == "taxolib/onto_path.py")
        self.assertEqual(entry["repository"], "myon-bioinformatics/ONTO")
        self.assertEqual(entry["source"], "ontolib/onto_path.py")
        self.assertEqual(hashlib.sha256(Path(onto_path.__file__).read_bytes()).hexdigest(), entry["sha256"])
        self.assertEqual(list(onto_path.ROOTS), ["ONTO"])
        self.assertEqual(onto_path.FLAGS, (("--onto-root", "ONTO"),))
        self.assertEqual(onto_path.ONTO_DIRNAME, "ONTO")
        self.assertEqual(onto_path.ONTO_MARKER, MARKER)
        self.assertEqual(onto_path.ONTO_MODULES, (MODULE,))


class CliResolutionTests(unittest.TestCase):
    def test_help_and_validate_do_not_resolve_onto(self):
        env = _cleared_env()
        env["ONTO_ROOT"] = "/no/such/onto"
        for args in (["--help"], ["validate", "--help"], ["coverage", "--help"], ["--version"]):
            result = run(args, env=env)
            self.assertEqual(result.returncode, 0, (args, result.stderr))
            self.assertNotIn("Traceback", result.stderr)
            self.assertNotIn("ONTO_ROOT", result.stderr)
        validated = run(["validate", "--json", "--", str(ROOT / "otl-relations.toon")], env=env)
        self.assertEqual(validated.returncode, 0, validated.stderr)
        self.assertTrue(json.loads(validated.stdout)["ok"])

    def test_omitted_table_outside_the_repository_is_absolute(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run(["validate", "--json"], cwd=tmp, env=_cleared_env())
        self.assertEqual(result.returncode, 0, result.stderr)
        recorded = json.loads(result.stdout)["inputs"][0]["path"]
        self.assertEqual(Path(recorded), ROOT / "otl-relations.toon")

    def test_short_command_infers_a_sibling_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "TaxOntOy"
            project.mkdir()
            onto = root / "ONTO"
            onto.mkdir()
            _touch(onto / MARKER, STUB)
            shutil.copy(ROOT / "taxontoy.py", project / "taxontoy.py")
            for name in ("taxolib", "vendor"):
                shutil.copytree(ROOT / name, project / name, ignore=shutil.ignore_patterns("__pycache__"))
            table = write_json(project, "table.json", minimal_table())
            args = ["coverage", "table.json", "--format", "json"]
            for wave, payload in fixture_graphs().items():
                path = write_json(project, f"{wave}.json", payload)
                args.extend(["--graph", f"{wave}={path.name}"])
            result = _run_script(project / "taxontoy.py", args, cwd=project, env=_cleared_env())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        body = json.loads(result.stdout)
        self.assertTrue(body["ok"])
        self.assertEqual((project / body["onto"]["path"]).resolve(), (onto / ALGORITHMS).resolve())
        self.assertTrue(any(item["path"] == "table.json" for item in body["inputs"]))

    def test_relative_onto_root_is_recorded_relative_to_the_working_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            onto = root / "ONTO"
            onto.mkdir()
            _touch(onto / MARKER, STUB)
            table = write_json(root, "table.json", minimal_table())
            args = ["coverage", str(table), "--onto-root", "ONTO", "--format", "json"]
            for wave, payload in fixture_graphs().items():
                path = write_json(root, f"{wave}.json", payload)
                args.extend(["--graph", f"{wave}={path}"])
            result = run(args, cwd=root, env=_cleared_env())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(json.loads(result.stdout)["onto"]["path"], "ONTO/ontolib/graph_algorithms.py")

    def test_abbreviated_long_options_are_rejected(self):
        env = _cleared_env()
        env["ONTO_ROOT"] = "/unused/onto"
        cases = (
            ["--vers"],
            ["structure", "graph.json", "--onto", "ONTO"],
            ["coverage", "--onto", "ONTO"],
            ["validate", "--form", "json"],
            ["candidates", "--gr", "audit=graph.json"],
            ["rank-unclassified", "graph.json", "--prof", "audit"],
            ["graph", "--mani", "manifest.json"],
            ["properties", "--str"],
            ["reconcile", "--pin", "pins.json"],
        )
        for args in cases:
            with self.subTest(args=args):
                result = run(args, env=env)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("error:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_explicit_root_beats_env_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good"
            bad = root / "bad"
            good.mkdir()
            bad.mkdir()
            _touch(good / MARKER, STUB)
            table = write_json(root, "table.json", minimal_table())
            graph_args = []
            for wave, payload in fixture_graphs().items():
                path = write_json(root, f"{wave}.json", payload)
                graph_args.extend(["--graph", f"{wave}={path}"])
            env = _cleared_env()
            env["ONTO_ROOT"] = str(good)
            refused = run(
                ["coverage", str(table), "--onto-root", str(bad), "--format", "json", *graph_args],
                env=env,
            )
            self.assertEqual(refused.returncode, 1)
            self.assertEqual(refused.stdout, "")
            self.assertIn("ONTO_ROOT", refused.stderr)
            self.assertNotIn("Traceback", refused.stderr)
            env["ONTO_ROOT"] = str(bad)
            stuck = run(["coverage", str(table), "--format", "json", *graph_args], env=env)
            self.assertEqual(stuck.returncode, 1)
            self.assertIn(str(bad.resolve()), stuck.stderr)
            self.assertNotIn("Traceback", stuck.stderr)
            chosen = run(
                ["coverage", str(table), f"--onto-root={good}", "--format", "json", *graph_args],
                env=env,
            )
            self.assertEqual(chosen.returncode, 0, chosen.stderr)
            missing_flag = run(["--onto-root"], env=_cleared_env())
            self.assertEqual(missing_flag.returncode, 1)
            self.assertIn("ONTO_ROOT", missing_flag.stderr)
            self.assertNotIn("Traceback", missing_flag.stderr)
            self.assertEqual(missing_flag.stderr.count("\n"), 1)

    def test_empty_graph_algorithms_is_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            onto = root / "onto"
            onto.mkdir()
            _touch(onto / MARKER, "")
            table = write_json(root, "table.json", minimal_table())
            args = ["coverage", str(table), "--onto-root", str(onto), "--format", "json"]
            for wave, payload in fixture_graphs().items():
                path = write_json(root, f"{wave}.json", payload)
                args.extend(["--graph", f"{wave}={path}"])
            result = run(args, env=_cleared_env())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stderr.count("\n"), 1)
        self.assertIn("graph_algorithms", result.stderr)

    def test_pythonpath_cannot_replace_the_resolved_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / "fake"
            good = root / "good"
            fake.mkdir()
            good.mkdir()
            _touch(fake / MARKER, 
                "def relation_cycles(*_a, **_k):\n"
                "    raise RuntimeError('WRONG_ONTO')\n"
                "def topological_order(*_a, **_k):\n"
                "    raise RuntimeError('WRONG_ONTO')\n",
            )
            _touch(good / MARKER, STUB)
            table = write_json(root, "table.json", minimal_table())
            args = ["coverage", str(table), "--onto-root", str(good), "--format", "json"]
            for wave, payload in fixture_graphs().items():
                path = write_json(root, f"{wave}.json", payload)
                args.extend(["--graph", f"{wave}={path}"])
            env = _cleared_env()
            env["PYTHONPATH"] = str(fake)
            result = run(args, env=env)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertNotIn("WRONG_ONTO", result.stderr)
        self.assertNotIn("WRONG_ONTO", result.stdout)


class ConftestTests(unittest.TestCase):
    def test_usage_error_names_the_env_var_and_checks_origin(self):
        self.enterContext(patch.dict(sys.modules))
        stub = types.ModuleType("pytest")

        class UsageError(Exception):
            pass

        stub.UsageError = UsageError
        saved_pytest = sys.modules.get("pytest")
        saved_module = sys.modules.get(MODULE)
        saved_path = list(sys.path)
        saved_root = os.environ.get("ONTO_ROOT")
        sys.modules["pytest"] = stub
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                onto = root / "ONTO"
                _touch(onto / MARKER, "marker = True\n")
                os.environ["ONTO_ROOT"] = str(onto)
                _forget_onto_module()
                spec = importlib.util.spec_from_file_location(
                    "toy_conftest_under_test", ROOT / "conftest.py",
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                with _cleared_roots():
                    with tempfile.TemporaryDirectory() as empty_name:
                        empty = Path(empty_name)
                        missing = empty / "nowhere"
                        missing.mkdir()
                        with self.assertRaises(UsageError) as raised:
                            module.activate(missing / "missing.py")
                    self.assertIn("ONTO_ROOT", str(raised.exception))
                    anchor = _touch(root / "app" / "tool.py", "")
                    _forget_onto_module()
                    found = module.activate(anchor)
                    self.assertEqual(found["ONTO"], onto.resolve())
                    fake = types.ModuleType(MODULE)
                    fake.__file__ = str(root / "other" / MARKER)
                    sys.modules[MODULE] = fake
                    with self.assertRaises(UsageError) as raised:
                        module.activate(anchor)
                    self.assertIn("出どころ", str(raised.exception))
                    self.assertIn("ONTO_ROOT", str(raised.exception))
                    self.assertEqual(module.collect_ignore, ["ONTO", "otl", "build"])
                    with patch.object(onto_path, "bind", side_effect=RuntimeError("boom")):
                        with self.assertRaises(RuntimeError):
                            module.activate(anchor)
        finally:
            if saved_pytest is None:
                sys.modules.pop("pytest", None)
            else:
                sys.modules["pytest"] = saved_pytest
            sys.path[:] = saved_path
            if saved_module is None:
                _forget_onto_module()
            else:
                sys.modules[MODULE] = saved_module
            if saved_root is None:
                os.environ.pop("ONTO_ROOT", None)
            else:
                os.environ["ONTO_ROOT"] = saved_root

if __name__ == "__main__":
    unittest.main()
