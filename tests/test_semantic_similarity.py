"""Semantic metrics consume the actual ONTO DAG ancestor implementation."""
from __future__ import annotations

import math
import unittest

import taxontoy
from taxolib.semantic_similarity import semantic_similarity


class SemanticSimilarityTests(unittest.TestCase):
    def make_graph(self, nodes, edges):
        root = taxontoy._onto_root(None)
        taxontoy.onto_path.verify_origin(root, ("onto",), taxontoy.onto_path.ONTO_ENV)
        from onto import Graph
        taxontoy._load_onto_module(root, "graph_algorithms", ("common_ancestors",))
        graph = Graph()
        for node in nodes:
            graph.add(node, "Concept")
        for child, parent in edges:
            graph.link(child, "is_a", parent)
        return graph

    def test_hand_calculated_multiple_ancestors_and_mica(self):
        g = self.make_graph("rabxy", [("a", "r"), ("b", "r"), ("x", "a"),
                                      ("x", "b"), ("y", "a"), ("y", "b")])
        ic = dict(zip("rabxy", [0, 2, 3, 4, 5]))
        before = list(g.edges)
        result = semantic_similarity(g, "x", "y", predicate="is_a", information_content=ic)
        self.assertEqual(result["lowest_common_ancestors"], ["a", "b"])
        self.assertEqual(result["most_informative_common_ancestors"], ["b"])
        self.assertEqual(result["ancestor_path_edges"], 2)
        expected = {"wu_palmer": 2/3, "leacock_chodorow": math.log(2),
                    "resnik": 3, "lin": 2/3, "jiang_conrath_distance": 3,
                    "jiang_conrath_similarity": .25}
        for key, value in expected.items():
            self.assertAlmostEqual(result["scores"][key], value)
        self.assertEqual(before, g.edges)
        reversed_result = semantic_similarity(g, "y", "x", predicate="is_a", information_content=ic)
        self.assertEqual(result["scores"], reversed_result["scores"])
        ic["a"] = 3
        self.assertEqual(semantic_similarity(g, "x", "y", predicate="is_a", information_content=ic)[
            "most_informative_common_ancestors"], ["a", "b"])

    def test_disconnected_identity_missing_and_zero_information(self):
        g = self.make_graph("raxq", [("a", "r"), ("x", "a")])
        g.link("x", "associated", "q")
        result = semantic_similarity(g, "x", "q", predicate="is_a")
        self.assertEqual(result["lowest_common_ancestors"], [])
        self.assertTrue(all(v is None for v in result["scores"].values()))
        result = semantic_similarity(g, "x", "x", predicate="is_a")
        self.assertEqual(result["scores"]["wu_palmer"], 1)
        self.assertAlmostEqual(result["scores"]["leacock_chodorow"], math.log(6))
        self.assertIsNone(result["scores"]["resnik"])
        result = semantic_similarity(g, "r", "r", predicate="is_a", information_content={"r": 0})
        self.assertEqual(result["scores"]["resnik"], 0)
        self.assertIsNone(result["scores"]["lin"])
        self.assertEqual(result["scores"]["jiang_conrath_distance"], 0)
        self.assertEqual(result["scores"]["jiang_conrath_similarity"], 1)

    def test_reversed_direction_and_longest_depth(self):
        g = self.make_graph("rabxy", [("r", "a"), ("a", "b"), ("b", "x"),
                                      ("b", "y"), ("r", "x")])
        result = semantic_similarity(g, "x", "y", predicate="is_a", parent_direction="in",
                                     information_content=dict(zip("rabxy", [0, 1, 2, 3, 4])))
        self.assertEqual(result["lowest_common_ancestors"], ["b"])
        self.assertAlmostEqual(result["scores"]["wu_palmer"], .75)
        self.assertAlmostEqual(result["scores"]["resnik"], 2)

    def test_reject_missing_nonfinite_and_nonmonotone_ic(self):
        g = self.make_graph("rax", [("a", "r"), ("x", "a")])
        for ic in ({"a": 2, "x": 3}, {"r": 0, "a": 3, "x": 2},
                   {"r": -1, "a": 1, "x": 2}, {"r": 0, "a": True, "x": 2},
                   {"r": 0, "a": float("nan"), "x": 2},
                   {"r": 0, "a": 1, "x": float("inf")}):
            with self.subTest(ic=ic), self.assertRaises(ValueError):
                semantic_similarity(g, "a", "x", predicate="is_a", information_content=ic)


if __name__ == "__main__":
    unittest.main()
