"""The written forms of formula symbols: one table for every repository that reads or prints a formula.

``math-notation.toon`` is the vocabulary, written in TOON. ``symbols`` pairs a
name people type after a backslash (``alpha``, ``le``, ``sin``) with the
character or word it stands for and with its kind; ``scripts`` pairs a plain
character with its raised and lowered forms (``3``, ``³``, ``₃``). This module
validates that table and hands out the pairs; how a formula is parsed or drawn
belongs to whoever does it (Ironmate), not here.

TOON is read by the caller's decoder (``toon_format.decode``): this module has
no codec of its own, so ``table`` takes one, and ``validate``, ``symbols`` and
``scripts`` work on the decoded document.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

__all__ = ["SCHEMA", "KINDS", "SOURCE", "table", "validate", "symbols", "scripts"]

SCHEMA = "taxontoy-math-notation/1"
# letter: a Greek letter · operator, relation, arrow, set, big: a sign · function: a word kept upright (sin)
# accent: a combining mark over one letter (dot) · layout: spacing or a word with nothing to show (quad, left)
KINDS = ("letter", "operator", "relation", "arrow", "set", "big", "function", "accent", "layout")
SOURCE = Path(__file__).with_name("math-notation.toon")


def validate(document):
    """The errors of a math-notation document, in reading order; an empty list means it is sound."""
    if not isinstance(document, dict) or set(document) - {"graph"} != {"schema", "symbols", "scripts"} or document.get("schema") != SCHEMA:
        return [f"the document has schema {SCHEMA!r}, symbols and scripts (and graph, which says what its columns are to a knowledge graph)"]
    errors, names = [], set()
    for part, fields in (("symbols", {"name", "char", "kind"}), ("scripts", {"plain", "raised", "lowered"})):
        rows = document[part]
        if not isinstance(rows, list) or not rows:
            errors.append(f"{part} is a list of at least one row")
            document = dict(document, **{part: []})
        elif not all(isinstance(row, dict) and set(row) == fields and all(isinstance(value, str) for value in row.values()) for row in rows):
            errors.append(f"each row of {part} has the text fields {', '.join(sorted(fields))}")
            document = dict(document, **{part: []})
    for at, row in enumerate(document["symbols"]):
        where, name, char, kind = f"symbols[{at}]", row["name"], row["char"], row["kind"]
        if not (name.isascii() and name.isalpha()):
            errors.append(f"{where}.name is ASCII letters")
        elif name in names:
            errors.append(f"{where}.name repeats {name}")
        names.add(name)
        if kind not in KINDS:
            errors.append(f"{where}.kind is one of {', '.join(KINDS)}")
        elif kind == "function" and char != name:
            errors.append(f"{where}.char of a function is its name")
        elif kind == "accent" and not (len(char) == 1 and unicodedata.combining(char)):
            errors.append(f"{where}.char of an accent is one combining mark")
        elif kind == "layout" and char.strip():
            errors.append(f"{where}.char of a layout word is spaces or nothing")
        elif kind not in ("function", "accent", "layout") and (len(char) != 1 or char.isascii() or char.isspace()):
            errors.append(f"{where}.char is one non-ASCII character")
    seen = {"plain": set(), "raised": set(), "lowered": set()}
    for at, row in enumerate(document["scripts"]):
        where = f"scripts[{at}]"
        if len(row["plain"]) != 1 or not row["plain"].isascii() or row["plain"].isspace():
            errors.append(f"{where}.plain is one ASCII character")
        if not (row["raised"] or row["lowered"]):
            errors.append(f"{where} has a raised or a lowered form")
        for form, value in row.items():
            if form != "plain" and value and (len(value) != 1 or unicodedata.normalize("NFKC", value).replace("−", "-") != row["plain"]):
                errors.append(f"{where}.{form} is the one character that reads as {row['plain']}")
            if value and value in seen[form]:
                errors.append(f"{where}.{form} repeats {value}")
            seen[form].add(value)
    return errors


def table(decode):
    """The committed vocabulary, decoded by the caller's TOON decoder and validated."""
    document = decode(SOURCE.read_text(encoding="utf-8"))
    errors = validate(document)
    if errors:
        raise ValueError(f"{SOURCE.name}: " + "; ".join(errors))
    return document


def symbols(document, *kinds):
    """``{name: char}`` of the symbols, all of them or only those of the given kinds, in the table's order."""
    unknown = set(kinds) - set(KINDS)
    if unknown:
        raise ValueError(f"unknown kind: {', '.join(sorted(unknown))}")
    return {row["name"]: row["char"] for row in document["symbols"] if not kinds or row["kind"] in kinds}


def scripts(document, form):
    """``{plain: raised}`` or ``{plain: lowered}`` (``form``), without the characters that have no such form."""
    if form not in ("raised", "lowered"):
        raise ValueError("form is raised or lowered")
    return {row["plain"]: row[form] for row in document["scripts"] if row[form]}
