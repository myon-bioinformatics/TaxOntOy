"""Internal checkout setup for existing ONTO-family consumers (stdlib only).

Public ONTO functionality lives in onto.py and the domain modules in ontolib.
This helper and its adjacent checkout-roots.json are private checkout wiring,
not an independently offered API. Existing vendor locks record adopted copies.
"""
from __future__ import annotations

import json
import os
import sys
from operator import itemgetter
from pathlib import Path

_PROFILE = json.loads(Path(__file__).with_name("checkout-roots.json").read_text(encoding="utf-8"))

ONTO_ENV = "ONTO_ROOT"
ONTO_DIRNAME = _PROFILE["onto_dirname"]
ONTO_MARKER = "ontolib/knowledgegraph.py"
ONTO_MODULES = ("ontolib.knowledgegraph",)
ONTO_FLAG = "--onto-root"

TAXONTOY_ENV = "TAXONTOY_ROOT"
TAXONTOY_DIRNAME = "TaxOntOy"
TAXONTOY_MARKER = "otl-relations.json"
TAXONTOY_MODULES = ()
TAXONTOY_FLAG = "--taxontoy-root"

OTL_ENV = "OTL_ROOT"
OTL_DIRNAME = "OnTautoLogy"
OTL_MARKER = "tautolib/ontautology_graphs.py"
OTL_MODULES = ("tautolib.ontautology_graphs",)
OTL_FLAG = "--otl-root"

_ROOT_SPECS = {
    "ONTO": {"env": ONTO_ENV, "dirname": ONTO_DIRNAME, "marker": ONTO_MARKER, "modules": ONTO_MODULES, "flag": ONTO_FLAG},
    "TaxOntOy": {"env": TAXONTOY_ENV, "dirname": TAXONTOY_DIRNAME, "marker": TAXONTOY_MARKER, "modules": TAXONTOY_MODULES, "flag": TAXONTOY_FLAG},
    "OnTautoLogy": {"env": OTL_ENV, "dirname": OTL_DIRNAME, "marker": OTL_MARKER, "modules": OTL_MODULES, "flag": OTL_FLAG},
}
ROOTS = {name: _ROOT_SPECS[name] for name in _PROFILE["roots"]}
FLAGS = tuple(zip(map(itemgetter("flag"), ROOTS.values()), ROOTS))
RESOLVED = {}


class RootError(FileNotFoundError):
    """Checkout を決められない。メッセージは環境変数の名前を含む。"""


def _missing(label, env_name, marker):
    return f"{label} が見つからない。{env_name}= を渡す（{marker} がある checkout）"


def _unmarked(label, env_name, marker, root):
    return f"{label} が見つからない（{root} に {marker} がない）。{env_name}= を渡す"


def _wrong_origin(problems, env_name):
    return "モジュールの出どころが不正（" + ", ".join(problems) + f"）。{env_name}= を渡す"


def _flag_needs_value(flag, env_name):
    return f"{flag} の値が無い。{env_name}= を渡す"


def _spec(name):
    try:
        return ROOTS[name]
    except KeyError:
        known = ", ".join(ROOTS)
        raise RootError(f"未知の checkout 名: {name}（{known}）") from None


def _anchor_dir(anchor):
    if anchor is None:
        return Path(__file__).resolve().parent.parent
    here = Path(anchor).expanduser().resolve()
    if here.is_file():
        return here.parent
    return here


def _dir_if_marked(directory, marker):
    directory = Path(directory).expanduser().resolve()
    if (directory / marker).is_file():
        return directory
    return None


def infer_checkout(dirname, marker, anchor=None):
    """隣の checkout を先に見て、なければ上へ辿ってマーカーを探す。"""
    here = _anchor_dir(anchor)
    if dirname == ".":
        found = _dir_if_marked(here, marker)
        if found is not None:
            return found
    found = _dir_if_marked(here.parent / dirname, marker)
    if found is not None:
        return found
    seen = {here.parent.resolve()}
    for candidate in (here, *here.parents):
        found = _dir_if_marked(candidate / dirname, marker)
        if found is not None:
            return found
        parent = candidate.resolve().parent
        if parent not in seen:
            seen.add(parent)
            found = _dir_if_marked(parent / dirname, marker)
            if found is not None:
                return found
    return None


def _explicit_text(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return ""
    return text


def _env_text(env_name):
    raw = os.environ.get(env_name)
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    return text


def _require_marker(root, marker, env_name, label):
    path = Path(root).expanduser().resolve()
    if not (path / marker).is_file():
        raise RootError(_unmarked(label, env_name, marker, path))
    return path


def _resolve(explicit, *, env_name, dirname, marker, label, anchor=None):
    """明示の引数、環境変数、推定。空の明示は環境変数へ落とさない。"""
    chosen = _explicit_text(explicit)
    if chosen is not None:
        if chosen == "":
            raise RootError(_missing(label, env_name, marker))
        return _require_marker(chosen, marker, env_name, label)
    chosen = _env_text(env_name)
    if chosen is not None:
        return _require_marker(chosen, marker, env_name, label)
    found = infer_checkout(dirname, marker, anchor)
    if found is None:
        raise RootError(_missing(label, env_name, marker))
    return _require_marker(found, marker, env_name, label)


def resolve_root(name, explicit=None, *, anchor=None):
    """``name`` は ROOTS のキー。明示、環境変数、隣、上への探索の順。"""
    spec = _spec(name)
    return _resolve(
        explicit,
        env_name=spec["env"],
        dirname=spec["dirname"],
        marker=spec["marker"],
        label=name,
        anchor=anchor,
    )


def marker_file(name, explicit=None, *, anchor=None):
    """解決した根にあるマーカーファイル。"""
    return resolve_root(name, explicit, anchor=anchor) / _spec(name)["marker"]


def install_root(root):
    """根を sys.path の先頭に置く。"""
    entry = str(Path(root).resolve())
    if entry in sys.path:
        sys.path.remove(entry)
    sys.path.insert(0, entry)
    return entry


def verify_origin(root, modules, env_name):
    """import 済みモジュールが ``root`` のものか確かめる。"""
    root = Path(root).resolve()
    problems = []
    for name in modules:
        module = sys.modules.get(name)
        if module is None:
            module = __import__(name, fromlist=("__name__",))
        origin = getattr(module, "__file__", None)
        expected_parent = root.joinpath(*name.split(".")[:-1])
        if origin is None or Path(origin).resolve().parent != expected_parent:
            shown = origin if origin is not None else "(なし)"
            problems.append(f"{name}={shown}")
    if problems:
        raise RootError(_wrong_origin(problems, env_name))
    return root


def import_roots():
    """Roots whose modules have to be imported before the program runs."""
    return tuple(name for name, spec in ROOTS.items() if spec["modules"])


def bind(anchor, explicit=None, *, names=None):
    """Resolve the named roots (every root when ``names`` is omitted).

    Environment variables are filled in only for roots this call resolves.
    A root with modules is put on ``sys.path`` and its origin is checked.
    """
    chosen = explicit or {}
    if names is None:
        selected = tuple(ROOTS)
    else:
        selected = tuple(names)
    found = {}
    for name in selected:
        spec = _spec(name)
        root = resolve_root(name, chosen.get(name), anchor=anchor)
        os.environ.setdefault(spec["env"], str(root))
        if spec["modules"]:
            install_root(root)
            verify_origin(root, spec["modules"], spec["env"])
        found[name] = root
    RESOLVED.clear()
    RESOLVED.update(found)
    return dict(found)


def explicit_from_argv(argv):
    """FLAGS の旗。同じ旗が複数なら最後を使う。値は根の名前から引く。"""
    found = {name: None for _flag, name in FLAGS}
    index = 0
    args = list(argv)
    while index < len(args):
        token = args[index]
        if token == "--":
            break
        handled = False
        for flag, name in FLAGS:
            env_name = ROOTS[name]["env"]
            if token == flag:
                if index + 1 >= len(args):
                    raise RootError(_flag_needs_value(flag, env_name))
                found[name] = args[index + 1]
                index += 2
                handled = True
                break
            prefix = flag + "="
            if token.startswith(prefix):
                found[name] = token[len(prefix):]
                index += 1
                handled = True
                break
        if not handled:
            index += 1
    return found
