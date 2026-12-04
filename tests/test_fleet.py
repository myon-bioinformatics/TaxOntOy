"""🚢 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): its locked bytes, and scripts."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("taxontoy_fleet_check", ROOT / "vendor/fleet_check.py")
fleet = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fleet)


class VendorLock(unittest.TestCase):
    def test_fleet_check_is_the_accepted_parent_commit(self):
        fleet.check_lock(ROOT, sources={
            "vendor/fleet_check.py": (fleet.PARENT, "fleet_check.py"),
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
        self.assertFalse((ROOT / ".github/workflows/python-result-parity.yml").exists())
        parity = fleet.workflow_job(ROOT, "python-result-parity")
        self.assertIn("github.event_name == 'pull_request' || github.event_name == 'push'", parity)
        self.assertIn('candidate-versions: "3.12"', parity)
        self.assertIn("compare-python-results@main", parity)
        lint = fleet.workflow_job(ROOT, "actionlint")
        self.assertIn("reusable-actionlint.yml@main", lint)
        self.assertIn("enforce-rfp: true", lint)
        collector = fleet.workflow_job(ROOT, "failure-identity")
        for expected in ("needs: [test, actionlint, python-result-parity, follow-main]", "if: ${{ !cancelled() }}",
                         "producer-failed: ${{ contains(needs.*.result, 'failure') }}",
                         "commit-sha: ${{ github.sha }}", "junit-py3.x/junit.xml",
                         "reusable-junit-identity.yml@main", "contents: read", "actions: read"):
            self.assertIn(expected, collector)
        self.assertNotIn(": write", collector)


class RegenerationContractTests(unittest.TestCase):
    @staticmethod
    def _load_ci_checks():
        # ONTO is on sys.path during integration tests and also has scripts/.
        spec = importlib.util.spec_from_file_location("taxontoy_ci_checks", ROOT / "scripts/ci_checks.py")
        ci_checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ci_checks)
        return ci_checks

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
        self.assertNotIn("OTL_REPORT_COMMIT", workflow)
        self.assertNotIn("repository: myon-bioinformatics/OnTautoLogy", workflow)
        self.assertNotIn(".github/workflows/ci.yml", script)

    def test_report_pin_is_independent_of_workflow_and_rejects_mutable_refs(self):
        import tempfile
        ci_checks = self._load_ci_checks()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "pyproject.toml"
            for pin in ("a" * 40, "main", "a" * 39, "A" * 40):
                manifest.write_text('[tool.taxontoy.reports]\notl_commit = "' + pin + '"\n',
                                    encoding="utf-8")
                if pin == "a" * 40:
                    self.assertEqual(ci_checks._report_commit(root), pin)
                else:
                    with self.assertRaises(ValueError):
                        ci_checks._report_commit(root)
            manifest.write_text("[project]\nname = 'fixture'\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing"):
                ci_checks._report_commit(root)

    def test_report_checkout_pins_real_git_and_cleans_failed_or_temporary_checkout(self):
        import subprocess
        import tempfile
        from unittest.mock import patch
        ci_checks = self._load_ci_checks()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            def git(*args):
                return ci_checks.run_command_bytes(
                    ci_checks.Command(["git", *args]), cwd=source).stdout.decode("utf-8").strip()

            git("init", "-q")
            (source / "input.json").write_text("{}\n", encoding="utf-8")
            git("add", "input.json")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "frozen input")
            commit = git("rev-parse", "HEAD")
            (root / "pyproject.toml").write_text(
                '[tool.taxontoy.reports]\notl_commit = "' + commit + '"\n', encoding="utf-8")

            with ci_checks._report_checkout(root, source) as checkout:
                self.assertEqual(checkout, source)
            self.assertTrue(source.exists())
            (source / "input.json").write_text("changed\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not clean"):
                with ci_checks._report_checkout(root, source):
                    self.fail("dirty checkout accepted")
            git("restore", "input.json")
            (source / "untracked.py").touch()
            with self.assertRaisesRegex(ValueError, "not clean"):
                with ci_checks._report_checkout(root, source):
                    self.fail("untracked source accepted")
            (source / "untracked.py").unlink()
            (source / "input.json").write_text("new revision\n", encoding="utf-8")
            git("add", "input.json")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "new revision")
            with self.assertRaisesRegex(ValueError, "declared commit"):
                with ci_checks._report_checkout(root, source):
                    self.fail("wrong revision accepted")

            # Supply the frozen commit from a real local Git repository, without network.
            target = root / "otl"
            execute = ci_checks.run_command
            def local_fetch(command, **kwargs):
                args = [str(source) if arg == "https://github.com/myon-bioinformatics/OnTautoLogy"
                        else arg for arg in command.argv]
                return execute(ci_checks.Command(args), **kwargs)

            with patch.object(ci_checks, "run_command", side_effect=local_fetch):
                with ci_checks._report_checkout(root, target) as checkout:
                    self.assertEqual((checkout / "input.json").read_text(encoding="utf-8"), "{}\n")
            self.assertFalse(target.exists())
            with patch.object(ci_checks, "run_command",
                              side_effect=subprocess.CalledProcessError(1, ["git", "fetch"])):
                with self.assertRaises(subprocess.CalledProcessError):
                    with ci_checks._report_checkout(root, target):
                        self.fail("failed fetch accepted")
            self.assertFalse(target.exists())

    def test_compare_or_update_fails_on_drift_and_updates_when_enabled(self):
        import tempfile
        ci_checks = self._load_ci_checks()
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
    def test_ci_preserves_binary_results_and_allowed_status(self):
        from runpy import run_path
        import subprocess
        import sys
        module = run_path(str(ROOT / "scripts/ci_checks.py"))
        self.assertNotIn("_run", module)
        binary = module["run_command_bytes"]
        self.assertIs(binary, module["_cli_args"]["run_command_bytes"])
        command = module["Command"]([sys.executable, "-c",
            "import sys; sys.stdout.buffer.write(b'\\xff\\r\\n'); raise SystemExit(2)"])
        result = binary(command, allowed_codes=(0, 2))
        self.assertEqual(result.stdout, b"\xff\r\n")
        self.assertEqual(result.returncode, 2)
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            binary(command)
        self.assertEqual(failure.exception.returncode, 2)
