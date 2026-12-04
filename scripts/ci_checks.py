"""Declarative CI entry points for TaxOntOy graph regeneration, inference checks, and follow-main verification."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
_cli_args = run_path(str(ROOT / "vendor/cli_args.py"))
Command = _cli_args["Command"]
run_command = _cli_args["run_command"]
run_command_bytes = _cli_args["run_command_bytes"]


def _ensure_checkouts(root: Path, onto_dir: Path, otl_dir: Path) -> tuple[bool, bool]:
    cloned_onto = False
    cloned_otl = False
    if not onto_dir.exists():
        run_command(Command(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/ONTO", str(onto_dir)]), cwd=root, capture=False, check=True)
        cloned_onto = True
    if not otl_dir.exists():
        workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        match = re.search(r"ref:\s*([0-9a-f]{40})\s*# OTL_REPORT_COMMIT\b", workflow)
        if not match:
            raise ValueError("missing OTL_REPORT_COMMIT in .github/workflows/ci.yml")
        run_command(Command(["git", "init", "-q", str(otl_dir)]), cwd=root, capture=False, check=True)
        run_command(Command(["git", "fetch", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/OnTautoLogy", match[1]]), cwd=otl_dir, capture=False, check=True)
        run_command(Command(["git", "checkout", "-q", "--detach", match[1]]), cwd=otl_dir, capture=False, check=True)
        cloned_otl = True
    return cloned_onto, cloned_otl


def _write_canonical_graph(payload: dict, destination: Path) -> None:
    if isinstance(payload.get("edges"), list):
        payload["edges"] = sorted(payload["edges"], key=lambda edge: json.dumps(edge, ensure_ascii=False, sort_keys=True))
    if isinstance(payload.get("nodes"), list):
        payload["nodes"] = sorted(payload["nodes"], key=lambda node: json.dumps(node, ensure_ascii=False, sort_keys=True))
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _compare_or_update(committed: Path, generated: Path, *, update: bool) -> None:
    if update:
        committed.write_bytes(generated.read_bytes())
        return
    old_lines = committed.read_text(encoding="utf-8").splitlines(keepends=True)
    new_lines = generated.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = list(difflib.unified_diff(old_lines, new_lines, fromfile=str(committed), tofile=str(generated)))
    if diff:
        sys.stdout.writelines(diff)
        raise SystemExit(1)


def _rel(root: Path, path: Path) -> str:
    """Return ``path`` relative to ``root`` when inside it (reports embed input paths verbatim)."""
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def build_graphs(root: Path, otl_dir: Path, build_dir: Path) -> None:
    """Build canonical audit, concepts, and cases graphs from OnTautoLogy into build_dir."""
    build_dir.mkdir(parents=True, exist_ok=True)
    audit = run_command_bytes(Command([sys.executable, "-S", str(otl_dir / "tautolib/gh_audit.py"), "audit",
                  str(otl_dir / "examples/audit-20261114.json")]), cwd=root, allowed_codes=(0, 2))
    _write_canonical_graph(json.loads(audit.stdout), build_dir / "audit.json")

    sys.path.insert(0, str(otl_dir))
    try:
        from ontautology import concept_edges  # type: ignore
    finally:
        if str(otl_dir) in sys.path:
            sys.path.remove(str(otl_dir))
    corpus = json.loads((otl_dir / "examples/concepts-20261115.json").read_text(encoding="utf-8"))
    _write_canonical_graph(concept_edges(corpus), build_dir / "concepts.json")

    cases = run_command_bytes(Command([sys.executable, "-S", str(otl_dir / "tools/tautology.py"), "cases",
                  str(otl_dir / "examples/concepts-20261115.json"), "--graph"]), cwd=root, allowed_codes=(0, 2))
    _write_canonical_graph(json.loads(cases.stdout), build_dir / "cases.json")


def cmd_regenerate(root: Path, *, update: bool = False, onto_dir: Path | None = None, otl_dir: Path | None = None) -> int:
    """Regenerate TaxOntOy JSON outputs and either diff against committed files or overwrite them."""
    onto_path = root / "ONTO" if onto_dir is None else onto_dir
    otl_path = root / "otl" if otl_dir is None else otl_dir
    build_dir = root / "build"
    # Committed reports record input paths verbatim, so graphs are passed relative to the checkout.
    rel = Path(_rel(root, build_dir))
    cloned_onto = cloned_otl = False
    if update:
        cloned_onto, cloned_otl = _ensure_checkouts(root, onto_path, otl_path)
    env = os.environ.copy()
    env["ONTO_ROOT"] = env.get("ONTO_ROOT") or str(onto_path)
    try:
        build_graphs(root, otl_path, build_dir)
        pairs: list[tuple[Path, Path]] = []

        def run_cli(args: list[str], output: Path, committed: Path) -> None:
            run_command(Command([sys.executable, "-S", str(root / "taxontoy.py"), *args, "--format", "json", "--output", _rel(root, output)]),
                 cwd=root, env=env, capture=False, check=True)
            pairs.append((committed, output))

        common_graphs = [
            "--graph", f"audit={rel / 'audit.json'}",
            "--graph", f"concepts={rel / 'concepts.json'}",
            "--graph", f"cases={rel / 'cases.json'}",
        ]
        run_cli(["coverage", *common_graphs], build_dir / "coverage.json", root / "coverage.json")
        run_cli(["candidates", *common_graphs], build_dir / "candidates.json", root / "candidates.json")
        run_cli(["graph"], build_dir / "repos-graph.json", root / "fixtures/repos/graph.json")
        run_cli(["properties"], build_dir / "repos-properties.json", root / "repos-properties.json")
        for profile in ("audit", "concepts", "cases"):
            run_cli(["rank-unclassified", str(rel / f"{profile}.json"), "--profile", profile],
                    build_dir / f"ranking-{profile}.json", root / f"ranking-{profile}.json")
        for committed, generated in pairs:
            _compare_or_update(committed, generated, update=update)
    finally:
        if update:
            if cloned_onto and onto_path.exists():
                shutil.rmtree(onto_path)
            if cloned_otl and otl_path.exists():
                shutil.rmtree(otl_path)
            if build_dir.exists():
                shutil.rmtree(build_dir)
    return 0


def cmd_inference(root: Path) -> int:
    """Verify ONTO checkout inference without env vars, then run stdlib unittest."""
    clean_env = os.environ.copy()
    for key in ("ONTO_ROOT", "ONTO_CHECKOUT", "TAXONTOY_TABLE", "TAXONTOY_GRAPH",
                "TAXONTOY_MANIFEST", "TAXONTOY_PIN_AUDIT", "TAXONTOY_REPO", "PYTHONPATH"):
        clean_env.pop(key, None)

    val = run_command_bytes(Command([sys.executable, "-S", str(root / "taxontoy.py"), "validate", "--format", "json"]),
               cwd=root, env=clean_env)
    report = json.loads(val.stdout)
    assert report["ok"] is True
    expected_sha = hashlib.sha256((root / "otl-relations.json").read_bytes()).hexdigest()
    assert report["inputs"] == [{"path": "otl-relations.json", "sha256": expected_sha}]
    assert report["command"] == "validate"

    build_dir = root / "build"
    rel = Path(_rel(root, build_dir))
    with tempfile.TemporaryDirectory() as tmp:
        out_cov = Path(tmp) / "inferred-coverage.json"
        run_command(Command([
            sys.executable, "-S", str(root / "taxontoy.py"), "coverage",
            "--graph", f"audit={rel / 'audit.json'}",
            "--graph", f"concepts={rel / 'concepts.json'}",
            "--graph", f"cases={rel / 'cases.json'}",
            "--format", "json", "--output", str(out_cov),
        ]), cwd=root, env=clean_env, capture=False, check=True)
        _compare_or_update(root / "coverage.json", out_cov, update=False)

    run_command(Command([sys.executable, "-S", "-m", "unittest", "discover", "-s", "tests", "-q"]), cwd=root, env=clean_env, capture=False, check=True)
    return 0


def cmd_follow_main_check(root: Path) -> int:
    """Clone ONTO into a temporary directory outside the repository and run stdlib unittest."""
    with tempfile.TemporaryDirectory(prefix="taxontoy-check.") as tmp:
        onto_dir = Path(tmp) / "ONTO"
        run_command(Command(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/ONTO", str(onto_dir)]), cwd=root, capture=False, check=True)
        env = os.environ.copy()
        env["ONTO_ROOT"] = str(onto_dir)
        run_command(Command([sys.executable, "-S", "-m", "unittest", "discover", "-s", "tests", "-q"]), cwd=root, env=env, capture=False, check=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    regen = sub.add_parser("regenerate", help="Regenerate TaxOntOy JSON outputs and verify or update committed files.")
    regen.add_argument("--update", action="store_true", help="Overwrite committed outputs and remove temporary checkouts.")
    sub.add_parser("inference", help="Verify ONTO inference without env vars and run unittest.")
    sub.add_parser("follow-main-check", help="Run unittest against a temporary ONTO clone.")
    args = parser.parse_args(argv)
    if args.command == "regenerate":
        return cmd_regenerate(ROOT, update=args.update)
    if args.command == "inference":
        return cmd_inference(ROOT)
    if args.command == "follow-main-check":
        return cmd_follow_main_check(ROOT)
    raise SystemExit(2)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        if isinstance(error.stderr, bytes):
            sys.stderr.buffer.write(error.stderr)
        elif error.stderr:
            sys.stderr.write(error.stderr)
        raise SystemExit(error.returncode) from None
