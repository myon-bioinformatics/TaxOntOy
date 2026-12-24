"""The emoji vocabulary is sound, and a word finds its faces by spelling, reading, stem or part."""
from __future__ import annotations

import copy
import unittest

from taxolib import emoji_moods


class EmojiMoodsTests(unittest.TestCase):
    def faces(self, word):
        return [(hit["emoji"], hit["match"]) for hit in emoji_moods.lookup(word)]

    def test_the_committed_table_is_sound(self):
        table = emoji_moods.table()
        self.assertEqual(emoji_moods.validate(table), [])
        self.assertEqual(len({face["emoji"] for face in table["faces"]}), len(table["faces"]))
        for face in table["faces"]:
            with self.subTest(face=face["emoji"]):
                self.assertGreaterEqual(len(face["feelings"]) + len(face["scenes"]), 3)
                for entry in face["feelings"] + face["scenes"]:
                    kanji = any("\u4e00" <= mark <= "\u9fff" for mark in entry["word"])
                    self.assertEqual(kanji, "kana" in entry, entry)       # a word in kanji carries its reading; kana needs none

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
        hit = emoji_moods.lookup("号泣")[0]
        self.assertEqual(hit, {"emoji": "😭", "word": "号泣", "kind": "scene", "match": "exact"})
        self.assertEqual(emoji_moods.lookup("悲しい")[0]["kind"], "feeling")
        for word in ("笑い", "泣き", "お祝い", "眠"):
            ranks = [("exact", "reading", "stem", "partial").index(hit["match"]) for hit in emoji_moods.lookup(word)]
            self.assertEqual(ranks, sorted(ranks), word)
        self.assertEqual(emoji_moods.emoji_for("かなしい"), "🙁")
        self.assertEqual(emoji_moods.emoji_for("号泣"), "😭")
        for bad in ("ぬるぽ", "", "  ", None, 3):
            with self.subTest(word=bad):
                with self.assertRaises(ValueError):
                    emoji_moods.emoji_for(bad)

    def test_a_better_match_of_the_same_face_wins(self):
        table = {"schema": emoji_moods.SCHEMA, "faces": [
            {"emoji": "🙂", "feelings": [{"word": "楽しみ", "kana": "たのしみ"}, {"word": "楽しい", "kana": "たのしい"}], "scenes": []},
            {"emoji": "🎉", "feelings": [], "scenes": [{"word": "楽しい会", "kana": "たのしいかい"}]}]}
        self.assertEqual(emoji_moods.validate(table), [])
        self.assertEqual([(hit["emoji"], hit["word"], hit["match"]) for hit in emoji_moods.lookup("楽しい", table)],
                         [("🙂", "楽しい", "exact"), ("🎉", "楽しい会", "partial")])

    def test_damaged_tables_are_refused(self):
        good = {"schema": emoji_moods.SCHEMA, "faces": [{"emoji": "🙂", "feelings": [{"word": "楽しい", "kana": "たのしい"}], "scenes": []}]}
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
            "word shape": lambda t: t["faces"][0]["feelings"].append({"kana": "あ"}), "spaced word": lambda t: t["faces"][0]["feelings"].append({"word": "a b"}),
            "katakana reading": lambda t: t["faces"][0]["feelings"][0].update(kana="タノシイ"),
            "repeated word": lambda t: t["faces"][0]["scenes"].append({"word": "楽しい", "kana": "たのしい"}),
        }
        for name, change in cases.items():
            with self.subTest(case=name):
                self.assertTrue(broken(change))
        self.assertTrue(emoji_moods.validate([]))


if __name__ == "__main__":
    unittest.main()
