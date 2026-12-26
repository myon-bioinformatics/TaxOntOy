"""Where the CLI finds what it needs: the bundled table, and ONTO's graph procedures as the pinned copy under taxolib/.

Nothing here reads a sibling checkout; there is no ONTO root to resolve any more.
"""
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import branchcov

from test_taxontoy import (
    ONTO_COPY,
    ROOT,
    _COVER_DIR,
    fixture_graphs,
    minimal_table,
    run,
    write_json,
)

STRUCTURE = {"schema": "structure-graph/1", "nodes": [{"id": "m", "type": "Model"}], "edges": []}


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


def _stage(directory):
    """A copy of exactly what the distribution ships: the launcher, taxolib/ and vendor/. No ONTO beside it."""
    project = Path(directory) / "TaxOntOy"
    project.mkdir()
    shutil.copy(ROOT / "taxontoy.py", project / "taxontoy.py")
    for name in ("taxolib", "vendor"):
        shutil.copytree(ROOT / name, project / name, ignore=shutil.ignore_patterns("__pycache__"))
    args = ["coverage", write_json(project, "table.json", minimal_table()).name, "--format", "json"]
    for wave, payload in fixture_graphs().items():
        args.extend(["--graph", f"{wave}={write_json(project, f'{wave}.json', payload).name}"])
    write_json(project, "structure.json", STRUCTURE)
    return project, args


class LayoutTests(unittest.TestCase):
    def test_onto_graph_procedures_are_locked_copies_and_the_resolver_is_gone(self):
        lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))
        rows = {row["destination"]: row for row in lock["files"] if row["repository"] == "myon-bioinformatics/ONTO"}
        self.assertEqual({name: row["source"] for name, row in rows.items()}, {
            "taxolib/graph_algorithms.py": "ontolib/graph_algorithms.py",
            "taxolib/ontology.py": "ontolib/ontology.py",
            "taxolib/ONTO-LICENSE": "LICENSE",
            "tests/onto.py": "onto.py",
        })
        for name, row in rows.items():
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), row["sha256"], name)
        self.assertEqual(len({row["commit"] for row in rows.values()}), 1)   # one ONTO revision, not a mix
        for retired in ("taxolib/onto_path.py", "taxolib/checkout-roots.json"):
            self.assertFalse((ROOT / retired).exists(), retired)
        source = (ROOT / "taxontoy.py").read_text(encoding="utf-8")
        for retired in ("onto_path", "ONTO_ROOT", "--onto-root", "ontolib"):
            self.assertNotIn(retired, source)


class CliResolutionTests(unittest.TestCase):
    def test_help_validate_and_version_need_nothing(self):
        env = _cleared_env()
        env["ONTO_ROOT"] = "/no/such/onto"
        for args in (["--help"], ["validate", "--help"], ["coverage", "--help"], ["structure", "--help"], ["--version"]):
            result = run(args, env=env)
            self.assertEqual(result.returncode, 0, (args, result.stderr))
            self.assertNotIn("Traceback", result.stderr)
            self.assertNotIn("onto-root", result.stdout)
        validated = run(["validate", "--json", "--", str(ROOT / "otl-relations.toon")], env=env)
        self.assertEqual(validated.returncode, 0, validated.stderr)
        self.assertTrue(json.loads(validated.stdout)["ok"])

    def test_omitted_table_outside_the_repository_is_absolute(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run(["validate", "--json"], cwd=tmp, env=_cleared_env())
        self.assertEqual(result.returncode, 0, result.stderr)
        recorded = json.loads(result.stdout)["inputs"][0]["path"]
        self.assertEqual(Path(recorded), ROOT / "otl-relations.toon")

    def test_a_relocated_copy_runs_with_nothing_beside_it(self):
        """📦 What olnm's pinned route installs: no ONTO checkout, no environment. coverage and structure still run."""
        with tempfile.TemporaryDirectory() as tmp:
            project, args = _stage(tmp)
            result = _run_script(project / "taxontoy.py", args, cwd=project, env=_cleared_env())
            shaped = _run_script(project / "taxontoy.py", ["structure", "structure.json"], cwd=project, env=_cleared_env())
            digest = hashlib.sha256((project / ONTO_COPY).read_bytes()).hexdigest()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        body = json.loads(result.stdout)
        self.assertTrue(body["ok"])
        self.assertEqual(body["onto"], {"path": ONTO_COPY, "sha256": digest})
        self.assertTrue(any(item["path"] == "table.json" for item in body["inputs"]))
        self.assertEqual(shaped.returncode, 0, shaped.stderr + shaped.stdout)
        self.assertTrue(json.loads(shaped.stdout)["ok"])

    def test_the_copy_is_required_and_pythonpath_cannot_replace_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            project, args = _stage(tmp)
            fake = Path(tmp) / "fake"
            for package in ("taxolib", "ontolib"):
                (fake / package).mkdir(parents=True)
                (fake / package / "__init__.py").touch()
                (fake / package / "graph_algorithms.py").write_text(
                    "def relation_cycles(*_a, **_k):\n    raise RuntimeError('WRONG_ONTO')\n"
                    "def topological_order(*_a, **_k):\n    raise RuntimeError('WRONG_ONTO')\n", encoding="utf-8")
            env = _cleared_env()
            env["PYTHONPATH"] = str(fake)
            shadowed = _run_script(project / "taxontoy.py", args, cwd=project, env=env)
            (project / ONTO_COPY).unlink()
            missing = _run_script(project / "taxontoy.py", args, cwd=project, env=_cleared_env())
        self.assertEqual(shadowed.returncode, 0, shadowed.stderr + shadowed.stdout)
        self.assertNotIn("WRONG_ONTO", shadowed.stderr + shadowed.stdout)
        self.assertNotEqual(missing.returncode, 0)
        self.assertEqual(missing.stdout, "")
        self.assertIn("graph_algorithms", missing.stderr)

    def test_abbreviated_and_retired_options_are_rejected(self):
        env = _cleared_env()
        cases = (
            ["--vers"],
            ["structure", "graph.json", "--onto-root", "ONTO"],
            ["coverage", "--onto-root", "ONTO"],
            ["coverage", "--onto-root=ONTO"],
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


class InstalledLayoutTests(unittest.TestCase):
    """📦 What the wheel installs: taxontoy.py and taxolib/ in site-packages, everything else under PREFIX/share/taxontoy."""

    def test_an_installed_copy_finds_its_files_under_share(self):
        import sys
        import tomllib

        declared = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["data-files"]
        with tempfile.TemporaryDirectory() as tmp:
            site, prefix, work = Path(tmp) / "site-packages", Path(tmp) / "prefix", Path(tmp) / "work"
            site.mkdir()
            work.mkdir()
            shutil.copy(ROOT / "taxontoy.py", site / "taxontoy.py")
            shutil.copytree(ROOT / "taxolib", site / "taxolib", ignore=shutil.ignore_patterns("__pycache__"))
            tracked = set(branchcov.cli_args.run_command(branchcov.cli_args.Command(["git", "ls-files"]), cwd=ROOT, encoding="utf-8").stdout.split())
            for target, sources in declared.items():      # exactly what pyproject.toml tells setuptools to place
                self.assertFalse(tracked and set(sources) - tracked, target)   # a clean CI checkout has every declared file
                self.assertTrue(target == "share/taxontoy" or target.startswith("share/taxontoy/"), target)
                (prefix / target).mkdir(parents=True, exist_ok=True)
                for source in sources:
                    self.assertEqual(Path(target).relative_to("share/taxontoy") / Path(source).name, Path(source), source)
                    shutil.copy(ROOT / source, prefix / target / Path(source).name)
            # Simulate the installed wheel's RECORD, including its data location.
            info = site / "taxontoy-0.6.0.dist-info"
            info.mkdir()
            (info / "METADATA").write_text("Name: taxontoy\nVersion: 0.6.0\n", encoding="utf-8")
            records = ["taxontoy.py,,", os.path.relpath(prefix / "share/taxontoy/otl-relations.toon", site) + ",,"]
            (info / "RECORD").write_text("\n".join(records) + "\n", encoding="utf-8")
            # An unrelated distribution can occupy these same names in site-packages.
            (site / "vendor").mkdir()
            (site / "vendor/cli_args.py").write_text("raise RuntimeError('WRONG_VENDOR')\n", encoding="utf-8")
            shutil.copy(ROOT / "otl-relations.toon", site / "otl-relations.toon")
            write_json(work, "structure.json", STRUCTURE)
            launch = ("import os, runpy, sys\nsys.prefix = sys.argv.pop(1)\nsys.argv[0] = sys.argv.pop(1)\n"
                      "sys.path.insert(0, os.path.dirname(sys.argv[0]))\n"
                      "runpy.run_path(sys.argv[0], run_name='__main__')\n")

            def installed(*args):
                return branchcov.cli_args.run_command(branchcov.cli_args.Command(
                    [sys.executable, "-S", "-c", launch, str(prefix), str(site / "taxontoy.py"), *args]),
                    cwd=work, encoding="utf-8", env=_cleared_env())

            validated = installed("validate", "--json")
            self.assertEqual(validated.returncode, 0, validated.stderr)
            report = json.loads(validated.stdout)
            self.assertTrue(report["ok"])
            self.assertEqual(Path(report["inputs"][0]["path"]), (prefix / "share/taxontoy/otl-relations.toon").resolve())
            for args in (["structure", "structure.json"], ["properties", "--format", "json"], ["graph", "--format", "json"]):
                with self.subTest(args=args):
                    result = installed(*args)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    json.loads(result.stdout)
            # Without the share/ tree the same copy cannot even read its table: the declaration is what makes it run.
            shutil.rmtree(prefix / "share")
            self.assertNotEqual(installed("validate", "--json").returncode, 0)

    def test_a_checkout_reads_its_files_in_place(self):
        from taxolib import shipped

        self.assertEqual(shipped("vendor/cli_args.py"), ROOT / "vendor/cli_args.py")
        self.assertEqual(shipped("otl-relations.toon"), ROOT / "otl-relations.toon")
        import sys
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            foreign = Path(tmp) / "share/taxontoy/no/such/file"
            foreign.parent.mkdir(parents=True)
            foreign.write_text("unrelated installation", encoding="utf-8")
            with patch.object(sys, "prefix", tmp):
                self.assertEqual(shipped("no/such/file"), ROOT / "no/such/file")
                self.assertFalse(shipped("no/such/file").exists())


class ConftestTests(unittest.TestCase):
    def test_conftest_only_keeps_report_inputs_out_of_collection(self):
        namespace = {}
        exec(compile((ROOT / "conftest.py").read_text(encoding="utf-8"), "conftest.py", "exec"), namespace)
        self.assertEqual(namespace["collect_ignore"], ["otl", "build"])
        self.assertNotIn("activate", namespace)


if __name__ == "__main__":
    unittest.main()
