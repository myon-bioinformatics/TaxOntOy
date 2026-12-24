"""The emoji vocabulary is sound, and a word finds its faces by spelling, reading, stem or part."""
from __future__ import annotations

import copy
import importlib.util
import unittest

from taxolib import emoji_moods


def word(surface, kana=""):
    return {"word": surface, "kana": kana}


def face(emoji, feelings, scenes):
    return {"emoji": emoji, "feelings": [word(*entry) for entry in feelings], "scenes": [word(*entry) for entry in scenes]}


# 🧪 A small table in the committed table's shape: the lookup is tested without a TOON codec.
TABLE = {"schema": emoji_moods.SCHEMA, "faces": [
    face("🙁", [("悲しい", "かなしい"), ("残念", "ざんねん")], [("しょんぼり",)]),
    face("😢", [("悲しい", "かなしい")], [("涙", "なみだ"), ("ほろり",)]),
    face("😭", [("悲しい", "かなしい"), ("感動", "かんどう")], [("号泣", "ごうきゅう"), ("大泣き", "おおなき")]),
    face("😘", [("愛情表現", "あいじょうひょうげん")], [("ファンサ",), ("投げキッス", "なげきっす")]),
    face("🥳", [], [("お祝い", "おいわい"), ("誕生日", "たんじょうび"), ("達成", "たっせい")]),
    face("😂", [("ウケる",)], [("爆笑", "ばくしょう"), ("笑い泣き", "わらいなき")]),
]}


class EmojiMoodsTests(unittest.TestCase):
    def faces(self, asked):
        return [(hit["emoji"], hit["match"]) for hit in emoji_moods.lookup(asked, TABLE)]

    def test_the_small_table_is_sound(self):
        self.assertEqual(emoji_moods.validate(TABLE), [])

    @unittest.skipUnless(importlib.util.find_spec("toon_format"), "the committed TOON table needs the caller's toon_format codec")
    def test_the_committed_table_is_sound(self):
        import toon_format
        table = emoji_moods.table(toon_format.decode)
        self.assertEqual(emoji_moods.validate(table), [])
        self.assertEqual(toon_format.encode(table) + "\n", emoji_moods.SOURCE.read_text(encoding="utf-8"))   # canonical TOON
        self.assertEqual(emoji_moods.emoji_for("ふぁんさ", table), "😘")
        self.assertEqual(len({face["emoji"] for face in table["faces"]}), len(table["faces"]))
        for face in table["faces"]:
            with self.subTest(face=face["emoji"]):
                self.assertGreaterEqual(len(face["feelings"]) + len(face["scenes"]), 3)
                for entry in face["feelings"] + face["scenes"]:
                    kanji = any("\u4e00" <= mark <= "\u9fff" for mark in entry["word"])
                    self.assertEqual(kanji, bool(entry["kana"]), entry)    # a word in kanji carries its reading; kana needs none

    def test_a_word_finds_its_faces_best_match_first(self):
        self.assertEqual(self.faces("悲しい"), [("🙁", "exact"), ("😢", "exact"), ("😭", "exact")])   # the table's order
        self.assertEqual(self.faces("かなしい"), [("🙁", "reading"), ("😢", "reading"), ("😭", "reading")])
        self.assertEqual(self.faces("カナシイ"), self.faces("かなしい"))                              # katakana is the same word
        self.assertEqual(self.faces("悲しみ"), [("🙁", "stem"), ("😢", "stem"), ("😭", "stem")])
        self.assertEqual(self.faces("ファンサ"), [("😘", "exact")])
        self.assertEqual(self.faces(" ふぁんさ "), [("😘", "exact")])
        self.assertEqual(self.faces("誕生日おめでとう"), [("🥳", "partial")])
        self.assertEqual(self.faces("😘"), [("😘", "exact")])
        self.assertEqual(self.faces("泣"), [])                                                      # one character is no partial match
        self.assertEqual(self.faces("ぬるぽ"), [])
        hit = emoji_moods.lookup("号泣", TABLE)[0]
        self.assertEqual(hit, {"emoji": "😭", "word": "号泣", "kind": "scene", "match": "exact"})
        self.assertEqual(emoji_moods.lookup("悲しい", TABLE)[0]["kind"], "feeling")
        for word in ("笑い", "泣き", "お祝い", "悲"):
            ranks = [("exact", "reading", "stem", "partial").index(hit["match"]) for hit in emoji_moods.lookup(word, TABLE)]
            self.assertEqual(ranks, sorted(ranks), word)
        self.assertEqual(emoji_moods.emoji_for("かなしい", TABLE), "🙁")
        self.assertEqual(emoji_moods.emoji_for("号泣", TABLE), "😭")
        for bad in ("ぬるぽ", "", "  ", None, 3):
            with self.subTest(word=bad):
                with self.assertRaises(ValueError):
                    emoji_moods.emoji_for(bad, TABLE)

    def test_a_better_match_of_the_same_face_wins(self):
        table = {"schema": emoji_moods.SCHEMA, "faces": [
            face("🙂", [("楽しみ", "たのしみ"), ("楽しい", "たのしい")], []), face("🎉", [], [("楽しい会", "たのしいかい")])]}
        self.assertEqual(emoji_moods.validate(table), [])
        self.assertEqual([(hit["emoji"], hit["word"], hit["match"]) for hit in emoji_moods.lookup("楽しい", table)],
                         [("🙂", "楽しい", "exact"), ("🎉", "楽しい会", "partial")])

    def test_damaged_tables_are_refused(self):
        good = {"schema": emoji_moods.SCHEMA, "faces": [face("🙂", [("楽しい", "たのしい")], [])]}
        self.assertEqual(emoji_moods.validate(good), [])

        def broken(change):
            table = copy.deepcopy(good)
            change(table)
            return emoji_moods.validate(table)
        cases = {
            "schema": lambda t: t.update(schema="other/1"), "extra key": lambda t: t.update(note="x"),
            "no faces": lambda t: t.update(faces=[]), "face shape": lambda t: t["faces"][0].pop("scenes"),
            "not an emoji": lambda t: t["faces"][0].update(emoji="abc"), "repeated emoji": lambda t: t["faces"].append(copy.deepcopy(t["faces"][0])),
            "no word": lambda t: t["faces"][0].update(feelings=[]), "kinds are lists": lambda t: t["faces"][0].update(scenes="x"),
            "word shape": lambda t: t["faces"][0]["feelings"].append({"kana": "あ"}), "no reading key": lambda t: t["faces"][0]["feelings"].append({"word": "あ"}),
            "spaced word": lambda t: t["faces"][0]["feelings"].append(word("a b")), "empty word": lambda t: t["faces"][0]["feelings"].append(word("")),
            "katakana reading": lambda t: t["faces"][0]["feelings"][0].update(kana="タノシイ"),
            "repeated word": lambda t: t["faces"][0]["scenes"].append(word("楽しい", "たのしい")),
        }
        for name, change in cases.items():
            with self.subTest(case=name):
                self.assertTrue(broken(change))
        self.assertTrue(emoji_moods.validate([]))


if __name__ == "__main__":
    unittest.main()
