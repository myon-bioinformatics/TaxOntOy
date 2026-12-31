"""The emoji signs are sound, and a control goes between its name, its emoji and its words both ways."""
from __future__ import annotations

import copy
import importlib.util
import unittest

from taxolib import emoji_signs

def sign_alone(name, table):
    """A sign whose emoji no other area uses."""
    return all(name not in names for names in emoji_signs.shared(table).values())


# 🧪 A small table in the committed table's shape: the round trip is tested without a TOON codec. 🔥 is in two areas on purpose.
TABLE = {"schema": emoji_signs.SCHEMA,
         "signs": {"switch": {"warm": "🔥 先に温める", "steps": "🪜 途中式"}, "header": {"settings": "⚙️ 全体設定"}, "world": {"heat": "🔥 熱波"}},
         "en": {"switch": {"warm": "Warm up ahead", "steps": "Steps"}, "header": {"settings": "Settings"}, "world": {"heat": "Heat wave"}}}


class EmojiSignsTests(unittest.TestCase):
    def test_the_small_table_is_sound(self):
        self.assertEqual(emoji_signs.validate(TABLE), [])

    @unittest.skipUnless(importlib.util.find_spec("toon_format"), "the committed TOON table needs the caller's toon_format codec")
    def test_the_committed_table_is_sound_and_every_sign_goes_both_ways(self):
        import toon_format
        table = emoji_signs.table(toon_format.decode)
        self.assertEqual(toon_format.encode(table) + "\n", emoji_signs.SOURCE.read_text(encoding="utf-8"))   # canonical TOON
        # 🧬 outlines are credited in the table, and the licence text ships beside it
        outlines = [name for area, names in table["icons"].items() for name in names if emoji_signs.icon(f"{area}.{name}", table)["schema"] == emoji_signs.PATH]
        self.assertGreaterEqual(len(outlines), 10)
        self.assertIn("MIT License", table["credits"]["fluent"])
        self.assertIn("Microsoft Corporation", (emoji_signs.SOURCE.parent / "fluentui-system-icons-LICENSE").read_text(encoding="utf-8"))
        shared = emoji_signs.shared(table)
        keepers = {emoji: names[0] for emoji, names in shared.items()}
        self.assertLessEqual({"🔥": "world.fire", "🧭": "world.radar", "🔗": "world.resonance"}.items(), keepers.items())   # 🪐 the virtual world took these first
        self.assertLessEqual({"💬": "header.chat", "✅": "state.done", "🚪": "header.sources"}.items(), keepers.items())      # then the header and the states
        self.assertEqual(emoji_signs.name_of("再生", table), "action.run")                      # another word for the same thing reads back to it
        self.assertEqual(emoji_signs.name_of("▶ Play", table, "action"), "action.run")
        self.assertEqual(emoji_signs.show("action.run", table, "both"), "▶ 実行")              # and the first word is the one shown
        # 🧬 a title is judged by its emoji's broad meaning, and the relations are a graph a walker can read
        self.assertEqual(emoji_signs.judge("📋 顔の項目と選べるもの", table)["verdict"], "kin")
        self.assertEqual(emoji_signs.judge("⚖️ 体重", table)["verdict"], "other")
        graph = emoji_signs.edges(table)
        self.assertIn({"kind": "narrower", "source": "kind.heat", "target": "switch.warm"}, graph)
        self.assertEqual({edge["kind"] for edge in graph}, {"narrower"})
        self.assertLessEqual({edge["target"] for edge in graph}, {f"{area}.{name}" for area, names in table["signs"].items() for name in names})
        # 🕸️ the rows ONTO's table_graph reads: every sign once, only columns that are there, and the same broad meanings as edges
        rows = emoji_signs.tables(table)
        self.assertEqual([row["name"] for row in rows["signs"]], [f"{area}.{name}" for area, names in table["signs"].items() for name in names])
        self.assertEqual([(row["kind"], row["name"]) for row in rows["signs"] if row["kind"]], [(edge["source"], edge["target"]) for edge in graph])
        self.assertLessEqual({edge["target"] for edge in graph}, {row["name"] for row in rows["signs"]})
        self.assertLessEqual({edge["source"] for edge in graph}, {row["name"] for row in rows["kinds"]})
        for part, column in (("nodes", "id"), ("nodes", "name"), ("edges", "column")):
            for place in rows["graph"][part]:
                self.assertTrue(all(place[column] in row for row in rows[place["table"]]), place)
        run = next(row for row in rows["signs"] if row["name"] == "action.run")
        self.assertEqual((run["emoji"], run["word"], run["also"][0]), ("▶", "実行", "再生"))
        self.assertEqual(emoji_signs.confusable(table), {})                                   # every other sign that shares one has its own icon
        self.assertEqual(list(table["signs"])[0], "world")                                    # areas are in priority order
        for names in shared.values():
            self.assertTrue(emoji_signs.keeps_emoji(names[0], table))
            icons = [emoji_signs.icon(name, table) for name in names[1:]]
            self.assertTrue(all(icons) and not any(emoji_signs.keeps_emoji(name, table) for name in names[1:]))
            self.assertEqual(len({str(sorted(grid.items())) for grid in icons}), len(icons))   # told apart by shape or colour
        count = 0
        for area, names in table["signs"].items():
            for short in names:
                name = f"{area}.{short}"
                with self.subTest(sign=name):
                    count += 1
                    for labels in emoji_signs.LABELS:
                        for lang in ("ja", "en"):
                            shown = emoji_signs.show(name, table, labels, lang)
                            self.assertEqual(emoji_signs.name_of(shown, table, area), name)      # name → shown → name, in its area
                            if emoji_signs.keeps_emoji(name, table) and labels != "emoji" or sign_alone(name, table):
                                self.assertEqual(emoji_signs.name_of(shown, table), name)        # and with no area, where its words settle it or no one shares it
        self.assertGreaterEqual(count, 30)
        self.assertEqual(emoji_signs.sign("switch.warm", table),
                         {"name": "switch.warm", "area": "switch", "emoji": "🔥", "word": "先に温める", "en": "Warm up ahead"})

    def test_a_sign_is_shown_as_emoji_words_or_both(self):
        self.assertEqual(emoji_signs.show("switch.warm", TABLE), "🔥")
        self.assertEqual(emoji_signs.show("switch.warm", TABLE, "words"), "先に温める")
        self.assertEqual(emoji_signs.show("switch.warm", TABLE, "words", "en"), "Warm up ahead")
        self.assertEqual(emoji_signs.show("switch.warm", TABLE, "both"), "🔥 先に温める")
        self.assertEqual(emoji_signs.show("switch.warm", TABLE, "both", "en"), "🔥 Warm up ahead")
        for bad in (("switch.warm", TABLE, "icon"), ("switch.warm", TABLE, "emoji", "fr"), ("switch.cold", TABLE), ("warm", TABLE), (None, TABLE)):
            with self.subTest(bad=bad[::2]):
                with self.assertRaises(ValueError):
                    emoji_signs.show(*bad)

    @unittest.skipUnless(importlib.util.find_spec("toon_format"), "the committed TOON table needs the caller's toon_format codec")
    def test_header_menu_marks_are_distinct_from_generic_more(self):
        import toon_format
        table = emoji_signs.table(toon_format.decode)
        for name, mark, ja, en in (
            ("header.screen", "⋮", "この画面の操作", "This screen"),
            ("header.places", "═", "行き先の一覧", "Places"),
        ):
            for lang, word in (("ja", ja), ("en", en)):
                for labels, expected in (("emoji", mark), ("words", word), ("both", f"{mark} {word}")):
                    with self.subTest(name=name, lang=lang, labels=labels):
                        shown = emoji_signs.show(name, table, labels, lang)
                        self.assertEqual(shown, expected)
                        self.assertEqual(emoji_signs.read(shown, table, "header"), [name])
                self.assertEqual(emoji_signs.judge(mark, table, "header", word)["verdict"], "same")
        for old in ("⋯", "🗒️", "⁝"):
            self.assertEqual(emoji_signs.read(old, table, "header"), [])
        self.assertEqual(emoji_signs.kind_of("⋯", table)["name"], "kind.more")
        self.assertNotIn({"kind": "narrower", "source": "kind.more", "target": "header.screen"},
                         emoji_signs.edges(table))
        signs = {row["name"]: row["emoji"] for row in emoji_signs.tables(table)["signs"]}
        self.assertEqual((signs["header.screen"], signs["header.places"]), ("⋮", "═"))

    def test_a_shown_text_is_read_back_to_its_name(self):
        for text in ("🪜", "途中式", "steps", " Steps ", "🪜 途中式", "🪜 Steps"):
            self.assertEqual(emoji_signs.read(text, TABLE), ["switch.steps"], text)
        self.assertEqual(emoji_signs.name_of("⚙", TABLE), "header.settings")              # with or without the presentation selector
        self.assertEqual(emoji_signs.read("🔥", TABLE), ["switch.warm", "world.heat"])    # shared: both, in table order
        self.assertEqual(emoji_signs.read("🔥", TABLE, "world"), ["world.heat"])
        self.assertEqual(emoji_signs.name_of("🔥", TABLE, "switch"), "switch.warm")
        self.assertEqual(emoji_signs.name_of("🔥 熱波", TABLE), "world.heat")              # the words settle it
        self.assertEqual(emoji_signs.read("🔥 途中式", TABLE), [])                         # an emoji with another sign's words is no sign
        self.assertEqual(emoji_signs.read("恐竜", TABLE), [])
        for bad, area in (("🔥", None), ("恐竜", None), ("🔥", "header"), ("", None), ("  ", None), (None, None), ("🔥", "nowhere")):
            with self.subTest(text=bad, area=area):
                with self.assertRaises(ValueError):
                    emoji_signs.name_of(bad, TABLE, area)

    def test_reuse_is_listed_not_hidden(self):
        self.assertEqual(emoji_signs.shared(TABLE), {"🔥": ["switch.warm", "world.heat"]})
        shown = ["🔥 先に温める", "🔥 鎮火", "🔥", "🪜 手順", "🦖 恐竜", "途中式", "⚙ Settings", None]
        self.assertEqual(emoji_signs.misused(shown, TABLE), [{"text": "🔥 鎮火", "emoji": "🔥", "names": ["switch.warm", "world.heat"]},
                                                             {"text": "🪜 手順", "emoji": "🪜", "names": ["switch.steps"]}])
        self.assertEqual(emoji_signs.misused(["🔥 熱波"], TABLE, "switch"), [{"text": "🔥 熱波", "emoji": "🔥", "names": ["switch.warm"]}])   # another area's sign
        self.assertEqual(emoji_signs.misused(["🔥 熱波"], TABLE, "world"), [])

    def test_a_sign_answers_to_its_other_words(self):
        table = copy.deepcopy(TABLE)
        table["signs"]["switch"]["warm"], table["en"]["switch"]["warm"] = "🔥 先に温める | 温める", "Warm up ahead | Warm up"
        self.assertEqual(emoji_signs.validate(table), [])
        self.assertEqual(emoji_signs.sign("switch.warm", table)["word"], "先に温める")
        self.assertEqual(emoji_signs.show("switch.warm", table, "both", "en"), "🔥 Warm up ahead")
        for text in ("温める", "🔥 温める", "warm up", "🔥 Warm up", "先に温める"):
            self.assertEqual(emoji_signs.name_of(text, table, "switch"), "switch.warm", text)
        self.assertEqual(emoji_signs.misused(["🔥 温める", "🔥 鎮火"], table, "switch"), [{"text": "🔥 鎮火", "emoji": "🔥", "names": ["switch.warm"]}])
        table["signs"]["switch"]["steps"] = "🪜 途中式 | 温める"
        self.assertEqual(emoji_signs.validate(table), ["signs.switch.steps repeats the word of switch.warm"])     # a word is one sign's in an area
        for bad in ("🔥 先に温める |", "🔥 先に温める|温める", "🔥  | 温める", "🔥 先に温める |  | 温める"):
            table = copy.deepcopy(TABLE)
            table["signs"]["switch"]["warm"] = bad
            self.assertEqual(emoji_signs.validate(table), ["signs.switch.warm is one emoji, a space and its words"], bad)

    def test_a_shown_text_is_judged_by_a_written_relation_not_excepted(self):
        table = {**copy.deepcopy(TABLE), "kinds": {"heat": "🔥 熱 | 温 | 火 | heat", "list": "📋 一覧 | 項目 | list"}}
        self.assertEqual(emoji_signs.validate(table), [])
        self.assertEqual(emoji_signs.VERDICTS, ("same", "kin", "other", "none"))

        def verdict(shown, area=None, said=""):
            found = emoji_signs.judge(shown, table, area, said)
            return found["verdict"], found["names"], found["kind"], found["cue"]

        self.assertEqual(verdict("🔥 先に温める"), ("same", ["switch.warm"], "kind.heat", None))            # a sign
        self.assertEqual(verdict("🔥"), ("same", ["switch.warm", "world.heat"], "kind.heat", None))         # several areas' sign
        self.assertEqual(verdict("🔥", "switch"), ("same", ["switch.warm"], "kind.heat", None))
        self.assertEqual(verdict("🔥", None, "熱波"), ("same", ["world.heat"], "kind.heat", None))          # what it is called settles it
        self.assertEqual(verdict("🔥 はじめの温度"), ("kin", [], "kind.heat", "温"))                        # a title of its emoji's kind
        self.assertEqual(verdict("🔥", None, "Heat map"), ("kin", [], "kind.heat", "heat"))                 # the word is in what it is called
        self.assertEqual(verdict("📋 顔の項目と選べるもの"), ("kin", [], "kind.list", "項目"))              # a kind with no sign of its own
        self.assertEqual(verdict("🔥 鎮める"), ("other", ["switch.warm", "world.heat"], "kind.heat", None))  # another meaning under one emoji
        self.assertEqual(verdict("📋 予定"), ("other", [], "kind.list", None))
        self.assertEqual(verdict("🪜 手順"), ("other", ["switch.steps"], None, None))                       # a sign's emoji with no kind written
        self.assertEqual(verdict("🪜 手順", "world"), ("none", [], None, None))                             # in one area, another area's emoji is nobody's
        self.assertEqual(verdict("🦖 恐竜"), ("none", [], None, None))                                      # nobody's emoji
        self.assertEqual(verdict("保存"), ("none", [], None, None))                                         # no emoji
        self.assertEqual(emoji_signs.kind_of("🔥", table), {"name": "kind.heat", "emoji": "🔥", "word": "熱", "cues": ["熱", "温", "火", "heat"]})
        self.assertIsNone(emoji_signs.kind_of("🪜", table))
        self.assertEqual(emoji_signs.edges(table), [{"kind": "narrower", "source": "kind.heat", "target": "switch.warm"},
                                                    {"kind": "narrower", "source": "kind.heat", "target": "world.heat"}])
        for bad in (("", table), ("  ", table), (None, table), ("🔥", table, None, 3)):
            with self.assertRaises(ValueError):
                emoji_signs.judge(*bad)
        self.assertEqual(emoji_signs.validate({**table, "kinds": {"heat": "🔥 熱", "fire": "🔥 火"}}), ["kinds.fire repeats the emoji of kinds.heat"])
        self.assertEqual(emoji_signs.validate({**table, "kinds": {"heat": "🔥 熱 | 熱"}}), ["kinds.heat repeats a word"])
        self.assertEqual(emoji_signs.validate({**table, "kinds": {"Heat": "🔥 熱"}}),
                         ["kinds.Heat is a lower-case name with one emoji, a space and the words that show it"])
        self.assertEqual(emoji_signs.validate({**table, "kinds": {"heat": "熱"}}),
                         ["kinds.heat is a lower-case name with one emoji, a space and the words that show it"])

    def test_an_icon_is_an_outline_or_dots_and_says_whose_shape_it_is(self):
        table = copy.deepcopy(TABLE)
        table["icons"] = {"switch": {"warm": "svg 24 2563eb M2 2H22V22H2Z"}}
        table["credits"] = {"fluent": "shapes from somebody, MIT"}
        self.assertEqual(emoji_signs.validate(table), [])
        self.assertEqual(emoji_signs.icon("switch.warm", table), {"schema": emoji_signs.PATH, "size": 24, "fill": "#2563eb", "d": "M2 2H22V22H2Z"})
        wrong = "icons.switch.warm is its colours (rrggbb), then a square of 8 to 16 rows of . and 1-9 that uses each colour, or svg, a view box size, a colour and closed SVG path data"
        for bad in ("svg 24 2563eb M2 2H22V22H2", "svg 24 blue M2 2Z", "svg 2563eb M2 2Z", 'svg 24 2563eb M2 2Z"/><script>', "svg 24 2563eb 2 2Z"):
            with self.subTest(bad=bad):
                self.assertEqual(emoji_signs.validate({**table, "icons": {"switch": {"warm": bad}}}), [wrong])
        self.assertEqual(emoji_signs.validate({**table, "credits": {"fluent": " "}}), ["credits are names with whose work it is and under which licence"])

    def test_a_shared_emoji_has_a_keeper_and_the_others_have_icons(self):
        flame = "f97316 fde047|...1....|..11....|..111.1.|.11211..|.112211.|.122221.|.112211.|..1111.."
        self.assertEqual(emoji_signs.keeper("🔥", TABLE), "switch.warm")                        # the first in the table keeps it
        self.assertTrue(emoji_signs.keeps_emoji("switch.warm", TABLE) and emoji_signs.keeps_emoji("switch.steps", TABLE))
        self.assertFalse(emoji_signs.keeps_emoji("world.heat", TABLE))
        self.assertEqual(emoji_signs.confusable(TABLE), {"🔥": ["world.heat"]})                 # shares 🔥 and has nothing of its own
        self.assertIsNone(emoji_signs.icon("world.heat", TABLE))
        drawn = {**copy.deepcopy(TABLE), "icons": {"world": {"heat": flame}}}
        self.assertEqual(emoji_signs.validate(drawn), [])
        self.assertEqual(emoji_signs.confusable(drawn), {})
        grid = emoji_signs.icon("world.heat", drawn)
        self.assertEqual((grid["schema"], grid["width"], grid["height"], grid["colors"]), (emoji_signs.GRID, 8, 8, ["#00000000", "#f97316ff", "#fde047ff"]))
        self.assertEqual(grid["pixels"][0], [0, 0, 0, 1, 0, 0, 0, 0])
        self.assertEqual(grid["pixels"][5], [0, 1, 2, 2, 2, 2, 1, 0])
        for bad in ("🦖", "", None, "warm"):
            with self.subTest(emoji=bad):
                with self.assertRaises(ValueError):
                    emoji_signs.keeper(bad, TABLE)
        for value, error in ((flame.replace("|..1111..", ""), "is its colours"), ("f97316|" + "|".join(["2......."] * 8), "is its colours"),    # not square; a colour it has not
                             ("f97316 fde047|" + "|".join(["1......."] * 8), "is its colours"), ("F97316|" + "|".join(["1......."] * 8), "is its colours")):   # an unused colour; upper case
            broken = {**copy.deepcopy(TABLE), "icons": {"world": {"heat": value}}}
            self.assertTrue(any(error in line for line in emoji_signs.validate(broken)), value)
        twice = {**copy.deepcopy(TABLE), "icons": {"world": {"heat": flame}, "switch": {"warm": flame}}}
        self.assertEqual(emoji_signs.validate(twice), ["icons.switch.warm repeats the icon of world.heat"])
        self.assertEqual(emoji_signs.validate({**copy.deepcopy(TABLE), "icons": {"world": {"cold": flame}}}), ["icons.world.cold has no signs.world.cold"])

    def test_an_unsound_table_says_where(self):
        def broken(change):
            table = copy.deepcopy(TABLE)
            change(table)
            return emoji_signs.validate(table)

        self.assertEqual(broken(lambda t: t["signs"]["switch"].update(heat="🔥 加熱") or t["en"]["switch"].update(heat="Heat")),
                         ["signs.switch.heat repeats the emoji of switch.warm"])       # one meaning per emoji in an area
        self.assertEqual(broken(lambda t: t["signs"]["switch"].update(again="🧊 途中式") or t["en"]["switch"].update(again="Again")),
                         ["signs.switch.again repeats the word of switch.steps"])
        self.assertEqual(broken(lambda t: t["en"]["switch"].update(steps="warm up AHEAD")), ["signs.switch.steps repeats the en of switch.warm"])
        self.assertEqual(broken(lambda t: t["signs"]["switch"].update(warm="先に温める")), ["signs.switch.warm is one emoji, a space and its words"])
        self.assertEqual(broken(lambda t: t["signs"]["switch"].update(warm="warm 先に温める")), ["signs.switch.warm is one emoji, a space and its words"])
        self.assertEqual(broken(lambda t: t["en"]["switch"].pop("steps")), ["en.switch has the names of signs.switch, in the same order"])
        self.assertEqual(broken(lambda t: t["en"].update(extra={"a": "A"})), ["en.extra has no signs.extra"])
        self.assertEqual(broken(lambda t: t["signs"].update(Bad={"a": "🧊 A"})), ["signs.Bad is a lower-case area with at least one name"])
        self.assertEqual(broken(lambda t: t.update(schema="other")), [f"the document has schema {emoji_signs.SCHEMA!r}, signs and en (and icons, kinds, credits, graph)"])
        self.assertEqual(emoji_signs.validate([]), [f"the document has schema {emoji_signs.SCHEMA!r}, signs and en (and icons, kinds, credits, graph)"])


if __name__ == "__main__":
    unittest.main()
