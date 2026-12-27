"""The emoji signs are sound, and a control goes between its name, its emoji and its words both ways."""
from __future__ import annotations

import copy
import importlib.util
import unittest

from taxolib import emoji_signs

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
        self.assertEqual(emoji_signs.shared(table), {})                    # no emoji is reused across the committed areas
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
                            self.assertEqual(emoji_signs.name_of(shown, table), name)            # and with no area, while none is shared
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
        self.assertEqual(broken(lambda t: t.update(schema="other")), [f"the document has schema {emoji_signs.SCHEMA!r}, signs and en"])
        self.assertEqual(emoji_signs.validate([]), [f"the document has schema {emoji_signs.SCHEMA!r}, signs and en"])


if __name__ == "__main__":
    unittest.main()
