"""Semantic similarity of terms in a declared taxonomic DAG.

Use ONTO's canonical common_ancestors (the pinned copy in taxolib/); no local traversal or graph model.
Information content (IC) must be supplied from a consistent external corpus
or explicitly declared intrinsic method. Never invent frequencies.
"""
from __future__ import annotations

import math

__all__ = ["semantic_similarity"]


def _ic(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError("information content must be finite and nonnegative")
    if value < 0 or not math.isfinite(value):
        raise ValueError("information content must be finite and nonnegative")
    return float(value)


def semantic_similarity(graph, left, right, *, predicate, parent_direction="out",
                        information_content=None):
    """Pairwise hierarchy and IC scores; no common ancestor means undefined.

    ``graph`` is an ONTO ``Graph``, so the caller already has ONTO's ``onto`` module; the
    ancestor procedure itself is the pinned copy in taxolib/. Loading this module needs neither. The selected predicate must
    represent a taxonomic ancestor relation, not arbitrary biological edges.

    Wu-Palmer uses the greatest score over all lowest common ancestors and
    longest root depth (root = 1). Leacock-Chodorow uses the shortest path
    constrained to go through a common ancestor (node count = edge count + 1)
    and graph-wide maximum depth. These are explicit rooted-DAG conventions.

    Resnik uses maximum IC over ALL common ancestors (MICA, all ties retained).
    Lin = 2*IC(MICA)/(IC(left)+IC(right)); undefined for a zero denominator.
    Jiang-Conrath is a distance, with a separately named 1/(1+d) similarity.
    IC must cover the queried ancestor union and be monotone along its direct
    parent edges. Values and their source/model are the caller's responsibility.
    """
    from taxolib.graph_algorithms import common_ancestors

    result = common_ancestors(graph, [left, right], predicate=predicate,
                              parent_direction=parent_direction)
    common = result["common_ancestors"]
    lowest = result["lowest_common_ancestors"]
    depths, distances = result["depth"], result["ancestor_distances"]
    scores = {
        "wu_palmer": None,
        "leacock_chodorow": None,
        "resnik": None,
        "lin": None,
        "jiang_conrath_distance": None,
        "jiang_conrath_similarity": None,
    }
    report = {"left": left, "right": right, "predicate": predicate,
              "parent_direction": parent_direction, "common_ancestors": common,
              "lowest_common_ancestors": lowest,
              "most_informative_common_ancestors": [], "ancestor_path_edges": None,
              "information_content_supplied": information_content is not None,
              "scores": scores}
    if common:
        scores["wu_palmer"] = max(
            2 * depths[node] / (depths[left] + depths[right]) for node in lowest)
        distance = min(distances[left][node] + distances[right][node] for node in common)
        report["ancestor_path_edges"] = distance
        scores["leacock_chodorow"] = math.log(2 * result["max_depth"] / (distance + 1))
    if information_content is None:
        return report
    union = distances[left].keys() | distances[right].keys()
    if not union <= information_content.keys():
        raise ValueError("missing information content for a queried ancestor")
    ic = {node: _ic(information_content[node]) for node in union}
    for s, p, t in graph.edges:
        if p != predicate or s not in union or t not in union:
            continue
        child, parent = (s, t) if parent_direction == "out" else (t, s)
        if ic[child] < ic[parent]:
            raise ValueError("information content decreases toward descendants")
    if not common:
        return report
    shared = max(ic[node] for node in common)
    report["most_informative_common_ancestors"] = [node for node in common if ic[node] == shared]
    scores["resnik"] = shared
    scale = max(ic[left], ic[right])
    if scale:
        scores["lin"] = (2 * (shared / scale)
                         / (ic[left] / scale + ic[right] / scale))
    distance = (ic[left] - shared) + (ic[right] - shared)
    if not math.isfinite(distance):
        raise ValueError("information-content distance exceeds finite range")
    scores["jiang_conrath_distance"] = distance
    scores["jiang_conrath_similarity"] = 1 / (1 + distance)
    return report
