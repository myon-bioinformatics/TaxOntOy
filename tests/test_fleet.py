"""🚢 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): its locked bytes, and scripts."""
import unittest
from pathlib import Path

from taxolib import load_cli_args

ROOT = Path(__file__).resolve().parents[1]
cli_args = load_cli_args()
fleet = cli_args.load_vendored("taxontoy_fleet_check", ROOT / "vendor/fleet_check.py")
ci_checks = cli_args.load_vendored("taxontoy_ci_checks", ROOT / "scripts/ci_checks.py")


class VendorLock(unittest.TestCase):
    def test_fleet_check_is_the_accepted_parent_commit(self):
        fleet.check_lock(ROOT, sources={
            "vendor/fleet_check.py": (fleet.PARENT, "tools/fleet_check.py"),
            "AGENTS.md": (fleet.PARENT, "templates/agents/TaxOntOy.md"),
            "vendor/cli_args.py": ("myon-bioinformatics/cli_args", "cli_args.py"),
            "vendor/cli_args-LICENSE": ("myon-bioinformatics/cli_args", "LICENSE"),
            "tests/branch_trace.py": ("myon-bioinformatics/xprobe", "scripts/branch_trace.py"),
            "tests/xprobe.py": ("myon-bioinformatics/xprobe", "xprobe.py"),
            "taxolib/onto_path.py": ("myon-bioinformatics/ONTO", "ontolib/onto_path.py"),
            "taxolib/ONTO-LICENSE": ("myon-bioinformatics/ONTO", "LICENSE"),
            "tests/xprobe-LICENSE": ("myon-bioinformatics/xprobe", "LICENSE"),
        })


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(ROOT)

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))

    def test_root_scripts_import_only_the_standard_library(self):
        root = fleet.repo_root(__file__)
        for path in sorted(root.glob("*.py")):
            if path.name != "conftest.py":
                fleet.check_imports(root, path.name)

    def test_no_top_level_vendor_package_imports(self):
        # 📦 vendored modules load by path under a repo-unique name (cli_args README: Loading a vendored copy)
        # CI and regeneration may stage ONTO and OnTautoLogy under the workspace; they are not this repo's sources
        self.assertEqual(fleet.check_no_vendor_package_imports(ROOT, skip=('ONTO', 'otl')), [])


class SharedJUnitHandoffTests(unittest.TestCase):
    def test_single_native_junit_suite_and_failure_handoff(self):
        job = fleet.workflow_job(ROOT, "test")
        self.assertEqual(job.count("-m pytest -q tests --junitxml=reports/junit.xml"), 1)
        self.assertIn("name: Run tests with native JUnit", job)
        self.assertNotIn("-m unittest discover", job)
        self.assertNotIn("steps.stdlib.outcome", job)
        self.assertIn("python -S scripts/ci_checks.py inference", job)
        self.assertIn("python -S scripts/ci_checks.py regenerate", job)
        self.assertNotIn("continue-on-error: true", job)
        upload = job.split("name: Preserve raw JUnit (including failed tests)", 1)[1]
        for expected in ("if: ${{ !cancelled() }}", "name: junit-py${{ matrix.python }}",
                         "path: reports/junit.xml", "if-no-files-found: error", "retention-days: 14"):
            self.assertIn(expected, upload)
        parity = fleet.workflow_job(ROOT, "python-result-parity")
        self.assertIn("github.event_name == 'pull_request' || github.event_name == 'push'", parity)
        self.assertIn('candidate-versions: "3.12"', parity)
        self.assertIn("compare-python-results@main", parity)
        lint = fleet.workflow_job(ROOT, "actionlint")
        self.assertIn("reusable-actionlint.yml@main", lint)
        self.assertIn("enforce-rfp: true", lint)
        collector = fleet.workflow_job(ROOT, "failure-identity")
        for expected in ("needs: [test, actionlint, python-result-parity, follow-main]",
                         "if: ${{ !cancelled() && (github.event.schedule != '53 0-19,21-23 * * *' || contains(needs.*.result, 'failure')) }}",
                         "producer-failed: ${{ contains(needs.*.result, 'failure') }}",
                         "commit-sha: ${{ github.event_name == 'schedule' && needs.follow-main.outputs.result-commit-sha || github.sha }}",
                         "junit-py3.x/junit.xml",
                         "reusable-junit-identity.yml@main", "contents: read", "actions: read"):
            self.assertIn(expected, collector)
        self.assertNotIn(": write", collector)

    def _assert_sentinel_gate(self, job):
        # 🐺 Err-o-RoadRunner watches the one suite run; 🎭 NagoyAction gates the declared propositions on its observation.
        deps, facts = ".test-deps/sentinel", "reports/sentinel/sentinel-facts.json"
        suite = ("uv run --no-project --python \"${{ matrix.python == '3.x' && '3' || matrix.python }}\" --with pytest==9.1.1"
                 " python -m pytest -q tests --junitxml=reports/junit.xml")
        observed = "        if: ${{ !cancelled() && hashFiles('reports/sentinel/sentinel-facts.json') != '' }}"
        steps = job.split("\n      - ")
        run = next(i for i, step in enumerate(steps) if "          " + suite in step.splitlines())
        folded = lambda step: " ".join(line.strip() for line in step.split("        run: >-\n", 1)[1].splitlines() if line.startswith("          "))
        self.assertEqual(folded(steps[run]), (  # default --exit-mode child: the step's exit code is pytest's
            f"uv run --no-project python -S {deps}/erroroadrunner/erroroadrunner.py run --timeout 300 --summary"
            f" --junit reports/junit.xml --report-json reports/sentinel/sentinel.json --facts-json {facts}"
            ' --require "finishes=timed_out == false" --require "not_hung=hung == false"'
            f' --expect "keeps_talking=longest_silence_seconds < 120" -- {suite}'))
        gate, keep = steps[run + 1], steps[run + 2]
        self.assertIn(observed, gate.splitlines())
        self.assertNotIn("continue-on-error", gate)
        self.assertEqual(folded(gate), (
            f"uv run --no-project python -S {deps}/nagoyaction/nagoyaction.py role-report {facts} --observation run={facts}"
            ' --scope "${{ github.run_id }}/attempt-${{ github.run_attempt }}/py${{ matrix.python }}"'
            f" --onto-source {deps}/onto/onto.py --pyth-source {deps}/pythdragoras/pythlib/conditions.py"
            f" --saka-source {deps}/sakanalytics/sakalib/metrics.py --report reports/sentinel/role-report.json"))
        # Not junit-*: the collector's expected reports stay exact.
        for expected in ("uses: actions/upload-artifact@", observed.strip(), "          name: sentinel-py${{ matrix.python }}",
                         "          path: reports/sentinel/", "          if-no-files-found: error", "          retention-days: 14"):
            self.assertIn(expected, keep)
        providers = {}
        for step in steps[:run]:
            if f"          path: {deps}/" in step:
                providers[step.split("          repository: ", 1)[1].splitlines()[0]] = step
        self.assertEqual(sorted(providers), [f"myon-bioinformatics/{name}" for name in (
            "Err-o-RoadRunner", "NagoyAction", "ONTO", "PythDRagoras", "SakAnalytics")])
        for step in providers.values():  # 🔁 own sources follow main; only the files the two commands load
            for expected in ("          ref: main", "          sparse-checkout: |", "          sparse-checkout-cone-mode: false",
                             "          persist-credentials: false"):
                self.assertIn(expected, step.splitlines())

    def test_suite_runs_under_the_sentinel_and_its_propositions_gate_the_job(self):
        job = fleet.workflow_job(ROOT, "test")
        self._assert_sentinel_gate(job)
        self.assertIn(".test-deps/", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
        gate_if = ("      - name: Gate the suite observation on its declared propositions\n"
                   "        if: ${{ !cancelled() && hashFiles('reports/sentinel/sentinel-facts.json') != '' }}")
        for old, new in (
                (' --require "not_hung=hung == false"', ""),
                ("run --timeout 300 --summary", "run --timeout 300 --summary --exit-mode signal"),
                (gate_if, gate_if + "\n        continue-on-error: true"),
                ("--observation run=reports/sentinel/sentinel-facts.json", "--observation run=reports/other.json"),
                ("name: sentinel-py${{ matrix.python }}", "name: junit-sentinel-py${{ matrix.python }}"),
                ("-q tests --junitxml=reports/junit.xml\n", "-q tests --junitxml=reports/junit.xml || true\n"),
                ("repository: myon-bioinformatics/PythDRagoras\n          ref: main", "repository: myon-bioinformatics/PythDRagoras\n          ref: v1")):
            with self.subTest(broken=new or old):
                mutated = job.replace(old, new)
                self.assertNotEqual(job, mutated)
                with self.assertRaises((AssertionError, StopIteration)):
                    self._assert_sentinel_gate(mutated)


class RegenerationContractTests(unittest.TestCase):
    def test_regenerate_uses_current_audit_module_and_keeps_byte_comparison(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("uv run --no-project python -S scripts/ci_checks.py regenerate", workflow)
        self.assertIn("uv run --no-project python -S scripts/ci_checks.py inference", workflow)
        self.assertIn("after: uv run --no-project python -S scripts/ci_checks.py regenerate --update", workflow)
        self.assertIn("check: uv run --no-project python -S scripts/ci_checks.py follow-main-check", workflow)
        script = (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
        self.assertIn('"tautolib/gh_audit.py"), "audit"', script)
        self.assertNotIn("gh_audit/gh_audit.py", script)
        self.assertIn("unified_diff", script)
        self.assertIn('root / "coverage.json"', script)
        inference = script.split("def cmd_inference(", 1)[1].split("\ndef ", 1)[0]
        self.assertNotIn('"-m", "unittest"', inference)
        self.assertEqual(inference.count('sys.executable, "-S"'), 2)
        self.assertIn("scripts/ci_checks.py report-onto-ref", workflow)
        self.assertIn("ref: ${{ steps.report-inputs.outputs.onto_commit }}", workflow)
        # 🔁 Only the sentinel's gate sources follow main (.test-deps/sentinel/); the report ONTO stays on its declared commit.
        self.assertEqual(workflow.count("ref: main"), 5)
        self.assertEqual(workflow.count("          ref: main\n          path: .test-deps/sentinel/"), 5)
        self.assertIn("ref: ${{ steps.report-inputs.outputs.onto_commit }}\n          path: ONTO\n", workflow)
        self.assertNotIn("OTL_REPORT_COMMIT", workflow)
        self.assertNotIn("repository: myon-bioinformatics/OnTautoLogy", workflow)
        self.assertNotIn(".github/workflows/ci.yml", script)

    def test_report_pin_is_independent_of_workflow_and_rejects_mutable_refs(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "pyproject.toml"
            for repository, key in (("OnTautoLogy", "otl_commit"), ("ONTO", "onto_commit")):
                for pin in ("a" * 40, "main", "a" * 39, "A" * 40):
                    with self.subTest(repository=repository, pin=pin):
                        manifest.write_text('[tool.taxontoy.reports]\n' + key + ' = "' + pin + '"\n',
                                            encoding="utf-8")
                        if pin == "a" * 40:
                            self.assertEqual(ci_checks._report_commit(root, repository), pin)
                        else:
                            with self.assertRaises(ValueError):
                                ci_checks._report_commit(root, repository)
                manifest.write_text("[project]\nname = 'fixture'\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "missing"):
                    ci_checks._report_commit(root, repository)

    def test_onto_ref_uses_manifest(self):
        import contextlib
        import io
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pin = "b" * 40
            (root / "pyproject.toml").write_text(
                '[tool.taxontoy.reports]\nonto_commit = "' + pin + '"\n', encoding="utf-8")
            out = io.StringIO()
            with patch.object(ci_checks, "ROOT", root), contextlib.redirect_stdout(out):
                self.assertEqual(ci_checks.main(["report-onto-ref"]), 0)
            self.assertEqual(out.getvalue(), "onto_commit=" + pin + "\n")
            output = root / "outputs"
            output.write_text("previous=value\n", encoding="utf-8")
            with patch.object(ci_checks, "ROOT", root):
                self.assertEqual(ci_checks.main(["report-onto-ref", "--github-output", str(output)]), 0)
            self.assertEqual(output.read_text(encoding="utf-8"), "previous=value\nonto_commit=" + pin + "\n")

    def test_report_checkout_pins_real_git_and_cleans_failed_or_temporary_checkout(self):
        import subprocess
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            def git(*args):
                return cli_args.run_command_bytes(
                    cli_args.Command(["git", *args]), cwd=source).stdout.decode("utf-8").strip()

            git("init", "-q")
            (source / "input.json").write_text("{}\n", encoding="utf-8")
            git("add", "input.json")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "frozen input")
            commit = git("rev-parse", "HEAD")
            (root / "pyproject.toml").write_text(
                '[tool.taxontoy.reports]\notl_commit = "' + commit + '"\nonto_commit = "' + commit + '"\n', encoding="utf-8")

            with ci_checks._report_checkout(root, source, "OnTautoLogy") as checkout:
                self.assertEqual(checkout, source)
            self.assertTrue(source.exists())
            with ci_checks._report_checkout(root, source, "ONTO") as checkout:
                self.assertEqual(checkout, source)
            (source / "input.json").write_text("changed\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not clean"):
                with ci_checks._report_checkout(root, source, "OnTautoLogy"):
                    self.fail("dirty checkout accepted")
            git("restore", "input.json")
            (source / "untracked.py").touch()
            with self.assertRaisesRegex(ValueError, "not clean"):
                with ci_checks._report_checkout(root, source, "OnTautoLogy"):
                    self.fail("untracked source accepted")
            (source / "untracked.py").unlink()
            (source / "input.json").write_text("new revision\n", encoding="utf-8")
            git("add", "input.json")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "new revision")
            with self.assertRaisesRegex(ValueError, "declared commit"):
                with ci_checks._report_checkout(root, source, "OnTautoLogy"):
                    self.fail("wrong revision accepted")
            with self.assertRaisesRegex(ValueError, "declared commit"):
                ci_checks.cmd_regenerate(root, onto_dir=source)
            self.assertFalse((root / "build").exists())

            # Supply the frozen commit from a real local Git repository, without network.
            target = root / "otl"
            execute = cli_args.run_command
            def local_fetch(command, **kwargs):
                args = [str(source) if arg in ("https://github.com/myon-bioinformatics/OnTautoLogy",
                                          "https://github.com/myon-bioinformatics/ONTO")
                        else arg for arg in command.argv]
                return execute(cli_args.Command(args), **kwargs)

            with patch.object(cli_args, "run_command", side_effect=local_fetch):
                with ci_checks._report_checkout(root, target, "OnTautoLogy") as checkout:
                    self.assertEqual((checkout / "input.json").read_text(encoding="utf-8"), "{}\n")
            self.assertFalse(target.exists())
            with patch.object(cli_args, "run_command", side_effect=local_fetch):
                with ci_checks._report_checkout(root, target, "ONTO") as checkout:
                    self.assertEqual((checkout / "input.json").read_text(encoding="utf-8"), "{}\n")
            self.assertFalse(target.exists())
            with patch.object(cli_args, "run_command",
                              side_effect=subprocess.CalledProcessError(1, ["git", "fetch"])):
                with self.assertRaises(subprocess.CalledProcessError):
                    with ci_checks._report_checkout(root, target, "OnTautoLogy"):
                        self.fail("failed fetch accepted")
            self.assertFalse(target.exists())

    def test_compare_or_update_fails_on_drift_and_updates_when_enabled(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            committed = Path(tmp) / "committed.json"
            generated = Path(tmp) / "generated.json"
            committed.write_text('{"a": 1}\n', encoding="utf-8")
            generated.write_text('{"a": 1}\n', encoding="utf-8")
            ci_checks._compare_or_update(committed, generated, update=False)
            generated.write_text('{"a": 2}\n', encoding="utf-8")
            with self.assertRaises(SystemExit) as cm:
                ci_checks._compare_or_update(committed, generated, update=False)
            self.assertEqual(cm.exception.code, 1)
            ci_checks._compare_or_update(committed, generated, update=True)
            self.assertEqual(committed.read_text(encoding="utf-8"), '{"a": 2}\n')



class CanonicalCommandTests(unittest.TestCase):
    def test_all_launchers_share_the_same_provider_and_reject_foreign_origin(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        import branchcov

        self.assertIs(load_cli_args(), cli_args)
        self.assertIs(branchcov.cli_args, cli_args)
        self.assertIs(ci_checks.cli_args, cli_args)
        self.assertIs(cli_args.load_vendored("taxontoy_fleet_check",
                                             ROOT / "vendor/fleet_check.py"), fleet)
        self.assertIs(cli_args.load_vendored("taxontoy_ci_checks",
                                             ROOT / "scripts/ci_checks.py"), ci_checks)
        with patch.dict(sys.modules, {"taxontoy_cli_args": SimpleNamespace(__file__=__file__)}):
            with self.assertRaisesRegex(ImportError, "another source"):
                load_cli_args()

    def test_retired_loader_reintroduction_is_detected(self):
        xprobe = cli_args.load_vendored("taxontoy_xprobe", ROOT / "tests/xprobe.py")
        options = {"names": ("runpy.run_path",),
                   "argument_patterns": ("cli_args.py", "*/cli_args.py", "*/xprobe.py"),
                   "resolve_imports": True}
        for path in ("scripts/ci_checks.py", "tests/branchcov.py",
                     "tests/test_fleet.py", "tests/test_onto_relocation.py"):
            source = (ROOT / path).read_text(encoding="utf-8")
            with self.subTest(path=path):
                self.assertEqual(xprobe.python_call_references(source, **options), [])
                # Use an alias so merely searching for the old spelling cannot pass.
                mutant = source + '\nimport runpy as retired_probe\nretired_probe.run_path("vendor/cli_args.py")\n'
                self.assertTrue(xprobe.python_call_references(mutant, **options))

    def test_retired_loader_mutation_plan_is_bound_to_live_source(self):
        probe = cli_args.load_vendored("taxontoy_xprobe", ROOT / "tests/xprobe.py")
        source = (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
        options = {"names": ("runpy.run_path",),
                   "argument_patterns": ("cli_args.py", "*/cli_args.py"),
                   "resolve_imports": True}
        context = {"source": source, "seed": 42, "count": 2,
                   "replacements": [
                       ("cli_args = load_cli_args()",
                        'import runpy as retired_probe\ncli_args = retired_probe.run_path("vendor/cli_args.py")'),
                       ("cli_args = load_cli_args()",
                        'from runpy import run_path as retired_loader\ncli_args = retired_loader("vendor/cli_args.py")'),
                   ]}

        def accepts(text):
            return not probe.python_call_references(text, **options)

        receipt = probe.probe_reference_mutations(**context, check=accepts)
        probe.verify_reference_mutation_receipt(receipt, context=context)
        self.assertEqual(receipt["candidate_total"], 2)
        self.assertEqual(receipt["detected"], 2, receipt)
        self.assertTrue(receipt["passed"], receipt)
        self.assertEqual(receipt, probe.probe_reference_mutations(**context, check=accepts))
        with self.assertRaisesRegex(ValueError, "plan digest"):
            probe.verify_reference_mutation_receipt(receipt, context=dict(context, count=3))
        with self.assertRaisesRegex(ValueError, "plan digest"):
            probe.verify_reference_mutation_receipt(
                dict(receipt, plan_sha256="0" * 64), context=context)
        partial_context = dict(context, count=1)
        partial = probe.probe_reference_mutations(**partial_context, check=accepts)
        probe.verify_reference_mutation_receipt(partial, context=partial_context)
        self.assertEqual(partial["selected_count"], 1)
        self.assertFalse(partial["passed"], partial)

    def test_report_graph_ignores_unrelated_loaded_ontautology(self):
        import json
        import sys
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text(
                '[tool.taxontoy.reports]\notl_commit = "' + "e" * 40 + '"\n',
                encoding="utf-8")
            otl = root / "otl"
            (otl / "examples").mkdir(parents=True)
            ledger = otl / "examples/concepts.jsonl"
            ledger.write_text('{"id":"concepts-20261115","document":{"record":"pinned"}}\n', encoding="utf-8")
            (otl / "ontautology.py").write_text(
                "import json\n"
                "def read_concept_corpora(path):\n"
                "    return {row['id']: row['document'] for row in map(json.loads, path.read_text().splitlines())}\n"
                "def concept_edges(corpus):\n    return {'nodes': [{'id': corpus['record']}], 'edges': []}\n",
                encoding="utf-8")
            decoy = SimpleNamespace(concept_edges=lambda _: self.fail("loaded unrelated OnTautoLogy"))
            name = "taxontoy_report_" + "e" * 40
            self.assertNotIn(name, sys.modules)
            before = list(sys.path)
            try:
                with patch.dict(sys.modules, {"ontautology": decoy}), patch.object(
                    cli_args, "run_command_bytes", return_value=SimpleNamespace(stdout=b'{"nodes":[],"edges":[]}'),
                ) as run:
                    ci_checks.build_graphs(root, otl, root / "build")
                    self.assertIn(f"{ledger}#concepts-20261115", run.call_args.args[0].argv)
                    data = json.loads((root / "build/concepts.json").read_text(encoding="utf-8"))
                    self.assertEqual(data["nodes"], [{"id": "pinned"}])
                    self.assertIs(sys.modules["ontautology"], decoy)
                    self.assertEqual(sys.path, before)
            finally:
                sys.modules.pop(name, None)

    def test_ci_preserves_binary_results_and_allowed_status(self):
        import subprocess
        import sys
        self.assertFalse(hasattr(ci_checks, "_run"))
        self.assertFalse(hasattr(ci_checks, "_cli_args"))
        self.assertIs(ci_checks.cli_args, cli_args)
        binary = cli_args.run_command_bytes
        command = cli_args.Command([sys.executable, "-c",
            "import sys; sys.stdout.buffer.write(b'\\xff\\r\\n'); raise SystemExit(2)"])
        result = binary(command, allowed_codes=(0, 2))
        self.assertEqual(result.stdout, b"\xff\r\n")
        self.assertEqual(result.returncode, 2)
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            binary(command)
        self.assertEqual(failure.exception.returncode, 2)
