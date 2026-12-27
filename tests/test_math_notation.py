import copy
import importlib.util
import unittest

from taxolib import math_notation

SMALL = {"schema": math_notation.SCHEMA,
         "symbols": [{"name": "alpha", "char": "α", "kind": "letter"}, {"name": "le", "char": "≤", "kind": "relation"},
                     {"name": "sin", "char": "sin", "kind": "function"}, {"name": "dot", "char": "\u0307", "kind": "accent"},
                     {"name": "quad", "char": " ", "kind": "layout"}, {"name": "left", "char": "", "kind": "layout"}],
         "scripts": [{"plain": "3", "raised": "³", "lowered": "₃"}, {"plain": "-", "raised": "⁻", "lowered": "₋"},
                     {"plain": "n", "raised": "ⁿ", "lowered": ""}]}


class MathNotationTests(unittest.TestCase):
    def test_the_small_table_is_sound_and_hands_out_its_pairs(self):
        self.assertEqual(math_notation.validate(SMALL), [])
        self.assertEqual(math_notation.symbols(SMALL, "letter", "relation"), {"alpha": "α", "le": "≤"})
        self.assertEqual(list(math_notation.symbols(SMALL)), ["alpha", "le", "sin", "dot", "quad", "left"])
        self.assertEqual(math_notation.scripts(SMALL, "raised"), {"3": "³", "-": "⁻", "n": "ⁿ"})
        self.assertEqual(math_notation.scripts(SMALL, "lowered"), {"3": "₃", "-": "₋"})   # 🕳 no lowered n in this table
        for call in (lambda: math_notation.symbols(SMALL, "emoji"), lambda: math_notation.scripts(SMALL, "tilted")):
            with self.assertRaises(ValueError):
                call()

    @unittest.skipUnless(importlib.util.find_spec("toon_format"), "the committed TOON table needs the caller's toon_format codec")
    def test_the_committed_table_is_sound_and_canonical(self):
        import toon_format
        table = math_notation.table(toon_format.decode)
        self.assertEqual(toon_format.encode(table) + "\n", math_notation.SOURCE.read_text(encoding="utf-8"))   # canonical TOON
        self.assertEqual({row["kind"] for row in table["symbols"]}, set(math_notation.KINDS))                       # 🕸️ graph: columns that are there
        self.assertEqual([(row["table"], row.get("column")) for part in ("nodes", "edges") for row in table["graph"][part]],
                         [("symbols", None), ("scripts", None), ("symbols", "kind")])
        names = math_notation.symbols(table)
        self.assertEqual((names["theta"], names["approx"], names["arctan"], names["left"]), ("θ", "≈", "arctan", ""))
        self.assertEqual({kind for kind in math_notation.KINDS if math_notation.symbols(table, kind)}, set(math_notation.KINDS))
        raised, lowered = math_notation.scripts(table, "raised"), math_notation.scripts(table, "lowered")
        self.assertEqual("".join(raised[mark] for mark in "-13"), "⁻¹³")
        self.assertEqual("".join(lowered[mark] for mark in "0"), "₀")
        self.assertEqual(len(set(raised.values())), len(raised))          # ↩ each raised form reads back to one character

    def test_damaged_tables_are_refused(self):
        def broken(change):
            document = copy.deepcopy(SMALL)
            change(document)
            return math_notation.validate(document)

        self.assertTrue(math_notation.validate([]) and math_notation.validate({"schema": "other", "symbols": [], "scripts": []}))
        cases = {
            "symbols is a list": lambda d: d.update(symbols=[]),
            "each row of scripts": lambda d: d["scripts"][0].pop("lowered"),
            "name is ASCII letters": lambda d: d["symbols"][0].update(name="α"),
            "repeats alpha": lambda d: d["symbols"][1].update(name="alpha"),
            "kind is one of": lambda d: d["symbols"][0].update(kind="emoji"),
            "char of a function is its name": lambda d: d["symbols"][2].update(char="sine"),
            "one combining mark": lambda d: d["symbols"][3].update(char="."),
            "spaces or nothing": lambda d: d["symbols"][4].update(char="x"),
            "one non-ASCII character": lambda d: d["symbols"][0].update(char="a"),
            "plain is one ASCII character": lambda d: d["scripts"][0].update(plain="３"),
            "a raised or a lowered form": lambda d: d["scripts"][2].update(raised=""),
            "reads as 3": lambda d: d["scripts"][0].update(raised="²"),
            "raised repeats": lambda d: d["scripts"].append({"plain": "3", "raised": "³", "lowered": ""}),
        }
        for said, change in cases.items():
            self.assertTrue(any(said in error for error in broken(change)), said)

    def test_a_damaged_committed_table_stops_the_reader(self):
        with self.assertRaises(ValueError):
            math_notation.table(lambda text: {"schema": math_notation.SCHEMA, "symbols": [], "scripts": []})


if __name__ == "__main__":
    unittest.main()
