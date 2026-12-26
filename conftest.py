"""pytest 用の入口。検査の正は unittest で、pytest は依存にしない。

ONTO のグラフ処理は taxolib/ に置いた固定の写し（vendor.lock.json）を使う。隣の checkout は探さない。
"""

# Report inputs and generated graphs are not this repo's tests.
collect_ignore = ["otl", "build"]
