# TaxOntOy

🌐 [GitHub Pages](https://myon-bioinformatics.github.io/TaxOntOy/) · 🏠 [Portfolio](https://myon-bioinformatics.github.io/)

<img src="https://myon-bioinformatics.github.io/TaxOntOy/icon.png" width="160" height="160" alt="TaxOntOy アイコン">

[otl-relations.toon](otl-relations.toon) は OnTautoLogy の第一弾（監査）、第二弾（概念）、第三弾（事例）の関係を、分析したい意味に対応づける最小の分類表です。キーは OTL のグラフ JSON に現れる関係名です。元の辺の向きと ID を保持します。

📜 表の原本は TOON です。`taxontoy` は Ironmate の `parse_json_or_toon`（`vendor/json_structure.py`、TOON コーデックは `vendor/toon_format/`、どちらも `vendor.lock.json` で固定）で読むので、引数や標準入力に渡す表は TOON でも JSON でもかまいません。

<img src="https://myon-bioinformatics.github.io/TaxOntOy/favicon.png" alt="" width="32" height="32"> [ファビコン（32 × 32 px）](https://myon-bioinformatics.github.io/TaxOntOy/favicon.png)

[![OnTautoLogy のグラフの関係名を TaxOntOy の分類表で意味クラスに対応づけ、TopOntoLogy で分類ごとの構造を調べる流れ](docs/assets/repository-concept.jpg)](docs/assets/repository-concept.jpg)

図の右列は構造分析を担当する TopOntoLogy（TOL）です。

第二弾では上位から下位へ向かう `narrower` と、両方向が別の辺になる `similarTo` を別々に集計します。第三弾では候補、人の判断記録、肯定を別々に数えます。否定クラス `negation` は知っていますが、固定した事例グラフに `holds false` の辺が無いので表には入れていません。その辺が現れたら未分類になり、検査が失敗します。未登録の関係は元のグラフに残ります。TopOntoLogy の `topology.py` は各弾のオブジェクトを関係名からクラス名への対応として読み、分類ごとの構造を集計します。OnTautoLogy が事例の判定を担当します。

分類表を生成するコマンドの出力は `python -S taxontoy.py validate - --json` に直接渡せます。レポートの `inputs` には標準入力を `-` として記録し、読み込んだバイト列のSHA-256を返します。

## 表の形

[otl-relations.schema.json](otl-relations.schema.json) が形です。検査そのものは標準ライブラリの `taxontoy validate` が行います。

- `audit` / `concepts` / `cases` の値はクラス名の文字列です。TopOntoLogy はこの形のまま読めます。
- クラスは `dependency`、`overlap`、`hierarchy`、`similarity`、`unknown-element`、`hypothesis`、`judgment-record`、`affirmation`、`negation` だけです。
- `direction` は分類した関係すべての向きです。`forward` は一方向、`mutual` は両方向を別の辺として保存、`undirected` は向きが無くグラフ JSON では一方向だけ記録します。クラスと向きが食い違うと検査は失敗します。
- `excluded` はグラフに現れるが、その弾の意味クラスには入れない関係です。`taxontoy-relations/2` では関係名の配列です。並べて重複なく書きます。`taxontoy-relations/3` では各要素がオブジェクトです。`relation`、`kind`、`since`（YYYY-MM-DD）、`reason` が要ります。`kind` は `out_of_scope` か `alias` です。`alias` は同じプロファイルで分類済みの正規の関係を `alias_of` で指します。`audit` の依存は `dependsOn`、変更パスが重なったPRの組は `duplicates` として数えます。`out_of_scope` に `alias_of` は書けません。分類と除外の両方に入る名前は失敗です。検査は `taxontoy-relations/2` もそのまま読みます。
- オブジェクトのキーが重複している JSON は失敗です。
- `properties` はクラスまたは関係ごとの性質です。使える名前は `transitive`、`symmetric`、`inverse_of`、`acyclic`、`disjoint_with` です。各宣言には `since`（YYYY-MM-DD）と `reason` が要ります。`inverse_of` は表にある相手を指し、相手も自分を逆として宣言していなければなりません。`symmetric` と `acyclic` は同時に宣言できません。`disjoint_with` が自分自身を指すと失敗です。クラスに書いた性質は、そのクラスの関係に引き継がれます。関係には任意で `domain` と `range` を書けます。値はノード型の配列 `types` と、`since`、`reason` です。型名は並べて重複なく書きます。`domain` は source の型、`range` は target の型です。宣言した側に無い型の辺は違反です。型が読めない端点も宣言の外です。ノードに型が無いグラフでは、この検査は省きます。

`dependsOn` は依存する側から前提への `forward`、`duplicates` は `undirected`、`narrower` は上位から下位への `forward`、`similarTo` は `mutual` です。

`repos` はリポジトリ同士の関係です。表に無くても `taxontoy-relations/2` のまま通ります。あるときは他のプロファイルと同じで、`direction` と `excluded.repos` が要ります。`audit` / `concepts` / `cases` の意味はそのままです。

公開リポジトリの記録に合わせ、提案名は次の表の名前にしています。

| 提案 | 表の名前 | 記録 |
| --- | --- | --- |
| `subtree-of` | `subtree` | Aoi の `child-heads.json` の `optional.subtree_prefix`。親リポジトリ `myon-bioinformatics/myon-bioinformatics` の `gh_ops.py` `subtree-push`（`1e6fce6cc2eda0717ef495c4355a6e19a3cf66ba`）。fleet の kind は `subtree` |
| `vendors` | `vendor` | `vendor-lock/1` の `files`。fleet の kind は `vendor`。launcher と license は fleet では別 kind で、表では lock のファイル行をすべて `vendor` にします |
| `pins` | `workflow-pin` | workflow の `uses: owner/repo@SHA` と、checkout の `repository` と `ref`。fleet の kind は `workflow-pin` |
| `consumes` | `consumes` | `aoi.py` の `SIBLINGS`。子が別の subtree ディレクトリを import します。fleet の `shared-tools` は別の consumer 記録です |

`source` はパスを持つリポジトリ、`target` は相手です。リポジトリ名は `owner/name` に揃え、`https://github.com/` と `git@github.com:` と末尾の `.git` を外し、大文字小文字を区別しません。`subtree`、`vendor`、`consumes`、`workflow-pin` の端点は同じ規則で折るので、表記が違ってもノードは一つです。出典の `repo` はマニフェストに書いた表記のままです。`subtree` は親から子で、`path` は prefix です。`vendor` はコピーを持つリポジトリから上流で、`path` は destination です。`prefix/vendor.lock.json` は親ではなく、その prefix の子のロックです。`workflow-pin` は workflow のあるリポジトリから固定先で、`path` は workflow ファイル、`pin` は小文字の SHA です。`uses:` の引用符と大文字の SHA を受けます。`repository` と `ref` は `actions/checkout` のステップから取ります。`consumes` は子から import 先で、配布パスは付けません。

パスの `.` は捨てます。`..` や空のパスはファイルの同一性になりません。`path` がある辺は、正規化できないときに端点だけの比較へは倒れません。`subtree` と `vendor` の違反は、パスが無くても `double_distribution` の件数に入ります。

`taxontoy graph --manifest` が読むファイルは、解決したあともマニフェストのディレクトリの中にあります。シンボリックリンクは、指す先がディレクトリの中でも外でも失敗です。

`subtree` と `vendor` は `disjoint_with` です。`source` が同じで `path` が一致する、または一方が他方のディレクトリ接頭辞であるとき、同じファイルとリポジトリの組を二通りに配っています。`taxontoy properties` は違反と、その辺を報告します。違反が無いときの終了コードは 0、あるときは 1、`--strict` のときは 2 です。

リポジトリの関係は、既存の OTL グラフ JSON（`nodes` と `edges`、関係名は `kind` または `relation`）で表します。記録から辺を作る `taxontoy graph` は、マニフェスト（📜 TOON 原本、Ironmate の `parse_toon` で読む）に書いたファイルだけを読みます。マニフェストを省くと `fixtures/repos/manifest.toon` を使います。

実データは Aoi `320126983a992e30730350c5e9b0e4051c0d33d4`、TopOntoLogy `7c0823b4e9c7ec541d1a1f14c77ac85b72b83cb3`、OnTautoLogy `1909829db345870361ad5c6368bdf2adc199459c` です。この範囲の二重配布は 0 件です。出典は [fixtures/repos/manifest.toon](fixtures/repos/manifest.toon) に repo、commit、path で残しています。

## 分野横断の概念階層と依存関係

Taxonomy は CI のクリティカルパスに限定しません。検査、科学データ、文書、
描画、知識分類などの上位概念・下位概念を同じ考え方で扱えます。
既存の分類表では `narrower` は上位から下位への `hierarchy`、
`dependsOn` は依存する側から前提への `dependency` です。
両者は別の関係です。上位概念への所属だけから実行順、優先度、
所要時間、成功・失敗を推定しません。

例えば「検証 → 静的検査」「検証 → 配布検査」の両方から
「ソース同一性検査」へ至る分類を考えます。下位概念は一つの親に
限定しません。同一の概念 ID を保持し、複数の経路で到達しても
一つの概念として数えます。「ソース同一性検査 → 配布物生成」
という実行依存は別の辺です。概念の親子、構成部分、実行依存、
類似、インスタンスの所属は、必要に応じて関係を区別します。

- TaxOntOy は関係の意味クラス・向き・性質を宣言する。
- ONTO の `onto.Graph.traverse` は関係を絞って
  上位（`direction="in"`）・下位（`direction="out"`）をたどる。
  `ontolib.graph_algorithms.topological_order` は選択した関係の循環を調べる。
- TopOntoLogy は分類ごとの構造を分析し、計算や実行の証跡は各正規提供元が持つ。
- 図は ascii_artist / DRAgoWing、文書構成は Markdown / PSWB に委譲する。

直接の親子辺と到達可能性から得た上位・下位の集合は区別します。
推移閉包を元の観測辺として追加しません。既存 OTL プロファイルに固有の
性質（例えば関係間の排他宣言）を任意の分類領域へ自動適用もしません。
この例は一般の概念グラフの利用方法であり、実際の CI 証跡や
既存 OTL プロファイルの完全な被覆を示すものではありません。
既存 CI の回帰では、複数の親、共有された下位概念、関係を限定した
到達可能性と循環検査を正規 ONTO API で確認します。

## 被覆

`taxontoy coverage` は、渡した OTL グラフの関係名を、分類済み・除外・未分類に分けます。三つの集合は互いに重ならず、足すとグラフに現れた関係名の全体になります。未分類が 1 件でもある、または表か除外リストにあってグラフに無い名前（stale）があるときは失敗です。割合の閾値はありません。

`taxontoy-relations/3` の被覆は、関係名の数に加えて辺の重みを出します。`edge_weight` は分類済みの辺、除外の辺、未分類の辺、壊れた辺を分け、分類済みの辺数 / すべての辺数を `classified_ratio` の分子と分母で書きます。小数にはしません。`domain` か `range` を宣言した関係は、宣言した型とグラフで見た (source の型, target の型) の差を `types` に出します。宣言にあって辺が無い組は `declared_only`、辺にあって宣言の外の組は `actual_only` です。ノードに型が無いときは注記だけを残します。`taxontoy-relations/2` の被覆には、この二つの欄は出ません。

`belongsTo` の `range` は `Repository` です。監査グラフでは source が File 542、ActionsRun 93、Commit 32、PullRequest 15、Branch 9 で、宣言した `domain` と一致します。分類済みの辺は監査で 38 / 2342（約 1.6%）、概念で 91 / 826（約 11%）です。

`taxontoy properties` は `disjoint_with` に加え、`domain` と `range` の外にある辺を違反として返します。違反が無いときの終了コードは 0、あるときは 1、`--strict` のときは 2 です。

`taxontoy reconcile` は、`repos` の `workflow-pin` 辺と、gh_identity の `pin-audit` が書いた `gh-identity-pin-audit/1` の JSON を集合として比べます。TOO は GitHub も gh_identity も呼びません。監査ファイルは `--pin-audit` です。`--repo` はその監査が対象にした workflow のあるリポジトリです。ピンは source、workflow の path、固定先、SHA で一意です。SHA とリポジトリ名は小文字に揃えます。同じ source、path、固定先で SHA だけが違う組は `different_sha` です。片方にしか無いピンは `only_taxontoy` と `only_pin_audit` です。SHA まで同じ組は `same` です。名前を伏せた `unavailable` は件数だけを `skipped` に入れ、リポジトリ名は出しません。差が無いときは 0、あるときは 1、`--strict` のときは 2 です。

辺の関係名は `kind` があればそれ、無ければ `relation` です。表を省くと、このプログラムの隣にある `otl-relations.toon` を使います。`properties` と `reconcile` でグラフもマニフェストも省くと `fixtures/repos/graph.json` を使います。循環検出とトポロジカル順は ONTO の `ontolib/graph_algorithms.py`（写しは `taxolib/graph_algorithms.py`）を、`coverage` と下記の `structure` で使います。この 2 つは `taxolib/` に置いた ONTO の固定の写し（`vendor.lock.json`）で動くので、ONTO の checkout も環境変数も要りません。

`coverage` の分類済み関係は `relations` に出ます。JSON の欄は `class`、`direction`、`edges`、`acyclic`、`symmetric`、`cycle_samples` です。text では `relation 名前 class クラス direction 向き edges 辺数 acyclic yes|no symmetric yes|no cycle_samples 件数` の 1 行です。`class` はその関係の分類、`direction` は表に書いた向き、`edges` は辺の本数、`symmetric` は辺が互いに逆向きにも揃っているかです。閉路の報告に載るのは、`acyclic`（非循環かどうか）と `cycle_samples`（サンプル閉路の件数）だけです。ノード ID は出しません。`structure` の出力は JSON だけで、包含のノード列とエラーの端点を含みます。欄は後述します。

`taxontoy coverage` は入力グラフの辺を関係名ごとに数えます。`taxontoy candidates` は畳まずに候補だけを出します。区切りの違い（`dependsOn` / `depends_on` / `depends-on`）、大文字小文字の違い、逆向きが常に対になる組、辺が常に逆向きにもある関係、端点の種類が二つ以上に割れる関係です。ノードに `type` が無いグラフでは多義の検出を省き、その旨を書きます。宣言と一致する候補には `declared` を付けますが、分類には使いません。`alias` の除外は、同じ端点・区切り・大文字小文字の候補を宣言済みにします。辺は足しません。

パスの前後の空白は除きます。空白だけの引数は、その引数が未設定です。

## 未分類の順位

`taxontoy rank-unclassified` は、1つの弾のグラフについて、その弾の分類に入っていない関係名を辺の多い順に並べます。数は、その名前をその弾の分類へ足したときに分類済みになる辺の本数です。除外リストの名前も、表に無い名前も、順位に入ります。行の `status` は `excluded` と `unclassified` で分かれます。集計も同じで、分類済み、除外、表に無い未分類、名前の無い辺を別々に数えます。四つを足すと辺の全体です。同じ本数は関係名の昇順です。出力の順はこれで決まります。

辺の関係名は `kind` があればそれ、無ければ `relation` です。`kind` が空、文字列でない、前後に空白が付いているときは、`relation` があってもそちらには倒しません。関係名が無い辺、文字列でない辺は順位に混ぜず、`nameless` として数えます。捨てません。端点が欠けていても、使える関係名があればその名前の本数に入ります。

別名の候補は、大文字小文字、区切り（`dependsOn` と `depends_on`）、端点がちょうど逆向きの組です。候補は順位の横に出すだけで、辺は足しません。分類済みの名前も候補に出ます。別の弾で分類済みの名前は `elsewhere` にその弾を書きます。

長いオプション名は省略せず指定します。ONTO のグラフ処理は `taxolib/` に置いた固定の写し（`vendor.lock.json`）を使うので、ONTO の場所の指定は要りません（`--onto-root` と `ONTO_ROOT` は廃止）。

```sh
python -S taxontoy.py validate otl-relations.toon
python -S taxontoy.py coverage otl-relations.toon \
  --graph audit=build/audit.json \
  --graph concepts=build/concepts.json \
  --graph cases=build/cases.json \
  --format json
python -S taxontoy.py candidates otl-relations.toon \
  --graph audit=build/audit.json \
  --graph concepts=build/concepts.json \
  --graph cases=build/cases.json \
  --format json
python -S taxontoy.py rank-unclassified build/audit.json otl-relations.toon \
  --profile audit \
  --format json
python -S taxontoy.py graph --manifest fixtures/repos/manifest.toon --format json
python -S taxontoy.py properties otl-relations.toon \
  --graph fixtures/repos/graph.json \
  --format json
uv run --no-project python -S -m unittest discover -s tests -v
```

今は表とマニフェストとリポジトリグラフを省けます。

```sh
python -S taxontoy.py validate
python -S taxontoy.py validate --json
python -S taxontoy.py coverage \
  --graph audit=build/audit.json \
  --graph concepts=build/concepts.json \
  --graph cases=build/cases.json \
  --format json
python -S taxontoy.py candidates \
  --graph audit=build/audit.json \
  --graph concepts=build/concepts.json \
  --graph cases=build/cases.json \
  --format json
python -S taxontoy.py rank-unclassified build/audit.json \
  --profile audit \
  --format json
python -S taxontoy.py graph --format json
python -S taxontoy.py properties --format json
python -S taxontoy.py reconcile \
  --pin-audit pin-audit.json \
  --repo owner/name \
  --format json
uv run --no-project python -S -m unittest discover -s tests -v
```

`--json` は `--format json` の省略です。両方を矛盾させて渡すと失敗します。`validate` の既定は text、`coverage` と `candidates` と `rank-unclassified` の既定は json です。報告にはツールの版、入力パス、各ファイルの sha256 が入ります。標準出力か `--output` で指定したファイル以外には書きません。表が壊れている、被覆が閉じていないときは終了コード 1、`--strict` のとき被覆の失敗は 2 です。順位の報告は、表を読めれば未分類や名前の無い辺があっても 0 です。

## 固定したグラフとの差分

[`reports.toon`](reports.toon) は、従来の `coverage.json`・`candidates.json`・`ranking-audit.json`・`ranking-concepts.json`・`ranking-cases.json`・`repos-properties.json` の6報告を1原本にまとめたTOONです。CLIのJSON出力は従来と同じであり、CIはTOONから既存の正規JSONを復元して実際の再生成と全バイトを照合します。旧個別JSONは[固定版](https://github.com/myon-bioinformatics/TaxOntOy/tree/257135dae1b0ee80ddfc6358344e58ba690ac074)で参照できます。5報告は、`pyproject.toml` の `[tool.taxontoy.reports]` に固定した OnTautoLogy のコミットと、`taxolib/` にある ONTO の写し（`coverage.json` がその sha256 を記録）から再生成する報告です。通常 CI と follow-main は同じ宣言を読み、取得した checkout の SHA と作業ツリーを確認します。報告入力の固定 SHA は自動追従の対象ではありません。`fixtures/repos/graph.json` は実データから作ったリポジトリ関係のグラフです。その性質の検査 `repos-properties.json` は同じTOON原本から復元します。CI は両方を同じ手順で作り直し、差分があれば失敗します。推移の成立と、宣言した非循環をグラフ上で証明することはここではありません。閉路の列挙は ONTO、サンプルのノード列は TopOntoLogy に残します。

Python 3.12 以降です（✅ 3.12 は SHA 照合で確認済み ／ 🧪 実装とテストは最新の 3.x ／ ⭐ 推奨: 最新の 3.x）。依存パッケージはありません。`since` は ASCII の `YYYY-MM-DD` だけです。テストは次です。テスト自身が行の実行を数えるため、プロセス内にトレーサを置きます。別のカバレッジ計測を同じプロセスに重ねると、プロセス内の行が数え漏れます。通常 CI は native JUnit を生成する全テストを一度だけ実行し、環境変数を除いた `python -S` の実 CLI で推論・出力の一致を確認します。定期 follow-main と手動の unittest は維持します。

```sh
uv run --no-project python -S -m unittest discover -s tests -v
```

## SSIS の分子構造を分類する

```sh
python -S taxontoy.py structure model.json
```

SSIS の `structure --output graph` で作った JSON を読み、モデル → 残基 → 原子の包含関係を ONTO の語彙検査とトポロジカル順序で検証します。原子間の接触候補は対称な組として数え、逆向きの重複・自己接触を検出します。接触で三角形ができても包含の循環には数えません。

残基名から標準核酸塩基、標準アミノ酸、その他の成分の件数を返します。「その他」には修飾残基・水・イオンなどが含まれます。出力は JSON だけです。`--format` はありません。`ok` は検証が通ったとき真です。`errors` は失敗の配列で、各要素は `kind` を持ちます。親の数が合わないときは `node`、不正な接触は `pair` が付きます。語彙の違反には `detail` と、ノードまたは辺の位置が付きます。`hierarchy` は包含辺のトポロジカル順です。閉路が無ければ `order` にノード ID が入り、`cycle` は `null` です。包含の循環があれば `cycle` にノード列（先頭を末尾にも繰り返す）が入り、`order` は空です。`containment_edges` は包含辺の本数、`distinct_contact_pairs` は接触の組の数です。`residue_classes` は `canonical-nucleotide`、`canonical-amino-acid`、`other-component` の件数です。入力グラフに `source_sha256` があれば、それをそのまま出します。検証に失敗したときの終了コードは 1 です。

### ONTO の写し

TaxOntOy が利用する機能は、ONTO の `ontolib/graph_algorithms.py` にある循環検査・トポロジカル順序・共通祖先と、`ontolib/ontology.py` の語彙検査です。この 2 ファイルを `taxolib/graph_algorithms.py`・`taxolib/ontology.py` として持ち、出典のコミットと同一性を `vendor.lock.json` に記録しています（follow-main で ONTO の main に追従）。

隣の checkout を探す仕組み（`taxolib/onto_path.py`、`checkout-roots.json`）は廃止しました。写しだけで動くので、固定 SHA で入れた `taxontoy` も単体で `coverage` と `structure` を実行できます。テストが使う ONTO の `Graph`（`onto.py`）は `tests/onto.py` に同じコミットの写しを置いています。

## 分岐計測の提供元

`tests/branch_trace.py` は xprobe の `scripts/branch_trace.py` を `vendor.lock.json` に記録した正規部品です。TaxOntOy の網羅検査は自分が所有する `taxontoy.py` と `conftest.py` を対象にします。利用側では固定 vendor の同一性、ローカル設定、実 CLI・移設検査を維持し、同じ内部検査を繰り返しません。

## 顔の絵文字を感情と場面で分類する

`taxolib/emoji-moods.toon` は、顔の絵文字を「合う感情」と「合う場面」の言葉で分類した語彙表です（TOON、`taxontoy-emoji-moods/1`）。😘 は感情が「愛情表現」、場面が「ファンサ」「投げキッス」です。同じ言葉が複数の顔にあってかまいません（「悲しい」は 🙁・😢・😭）。漢字の言葉には読み（ひらがな）を付け、かなの言葉の読みは空にします。顔をどう描くかは描く側（PySaiyanWeBoo の丸顔など）の持ち物で、この表には入れません。

```toon
- emoji: 😘
  feelings[1]{word,kana}:
    愛情表現,あいじょうひょうげん
  scenes[2]{word,kana}:
    ファンサ,""
    投げキッス,なげきっす
```

TaxOntOy は TOON の読み取りを持たないので、呼ぶ側のデコーダ（`toon_format.decode`）を渡します。

```python
import toon_format
from taxolib import emoji_moods

table = emoji_moods.table(toon_format.decode)   # 読んで検査した表
emoji_moods.lookup("かなしい", table)             # 🙁・😢・😭（読みで一致）
emoji_moods.lookup("悲しみ", table)               # 同じ3つ（送り仮名を除いた語幹で一致）
emoji_moods.emoji_for("ファンサ", table)          # "😘"
```

`lookup` は候補を一致のよい順に返します。一致は `exact`（同じ言葉）、`reading`（読みが同じ。カタカナはひらがなとして扱う）、`stem`（末尾のひらがなを除くと同じ）、`partial`（2文字以上で、どちらかがもう一方を含む）の4段階で、同じ段階の中は表の順です。1件は `{"emoji", "word", "kind", "match"}` で、`kind` は `feeling` か `scene` です。`emoji_for` は最初の1つを返し、どの顔にも結びつかない言葉は `ValueError` にします。`validate(document)` は表の誤り（絵文字の重複、読みがひらがなでない、言葉のない顔など）を一覧で返します。

## 絵文字の意味を 1 つに決める（ボタン・状態のしるし）

`taxolib/emoji-signs.toon` は、ボタンや状態に使う絵文字が何を表すかを 1 か所に書いた対応表です（TOON、`taxontoy-emoji-signs/1`）。書き方は「名前: 絵文字 言葉」で、区分（`header`・`switch`・`setting`・`state`・`action`）の下に並べます。英語の言葉は、同じ名前で `en` の下に書きます。

```toon
signs:
  switch:
    warm: 🔥 先に温める
    steps: 🪜 途中式
en:
  switch:
    warm: Warm up ahead
    steps: Steps
```

しるしの名前は「区分.名前」（`switch.warm`）です。1 つの区分の中では、絵文字・日本語の言葉・英語の言葉はそれぞれ 1 つのしるしだけが使えます。だから、名前から表示へも、表示から名前へも行き来できます。

```python
import toon_format
from taxolib import emoji_signs

table = emoji_signs.table(toon_format.decode)              # 読んで検査した表
emoji_signs.show("switch.warm", table)                     # "🔥"
emoji_signs.show("switch.warm", table, "words", "en")      # "Warm up ahead"
emoji_signs.show("switch.warm", table, "both")             # "🔥 先に温める"
emoji_signs.name_of("🔥", table, "switch")                 # "switch.warm"（絵文字から）
emoji_signs.name_of("Warm up ahead", table)                # "switch.warm"（言葉から）
emoji_signs.shared(table)                                  # 複数の区分で使っている絵文字（いまは {}）
emoji_signs.misused(["🔥 熱波", "🔥 先に温める"], table)   # 🔥 を別の言葉で使っている「🔥 熱波」だけ
```

- `show` は絵文字だけ（`emoji`）・言葉だけ（`words`）・両方（`both`）のどれを出すかを決めます。画面も端末もテストも、この 1 つの決まりを使えます。
- `read` と `name_of` は、絵文字・言葉・「絵文字 言葉」のどれからでも名前を返します。同じ絵文字を複数の区分で使っているときは、区分を指定します。
- `shared` と `misused` は使い回しの一覧です。`misused` は、表にある絵文字を別の言葉に付けている表示を、もとのしるしの名前と一緒に返します。
- 同じ意味の別の言い方は ` | ` で並べます（`run: ▶ 実行 | 再生 | 計算`、英語も同じ数だけでなくてよい）。表示に使うのは最初の言葉で、どの言葉からも同じ名前に戻れます。
- どのページにどのボタンがあるか、どう描くかは、描く側（絵は DRAgoWing、ページは PySaiyanWeBoo）と各ページの担当です。ここは対応と検査だけを持ちます。

### 絵は SVG の形でもよい（ドットにこだわらない）

`icons` の値は 2 通り書けます。ドットの絵（色と行）か、SVG の形（`svg`、枠の大きさ、色、パスの `d`）です。

```toon
icons:
  switch:
    warm: svg 24 2563eb M12.5383 4.29449C…Z
credits:
  fluent: icons written as svg are from microsoft/fluentui-system-icons (24 regular, …), MIT License, …
```

`icon("switch.warm", table)` は `{"schema": "taxontoy-icon-path/1", "size": 24, "fill": "#2563eb", "d": "…"}` を返します（ドットの絵はこれまでどおり `ironmate-pixel-grid/1`）。いまの SVG の形は Microsoft の Fluent UI System Icons（MIT）から取り、色だけこちらで決めています。出どころとライセンスは表の `credits` に書き、ライセンス全文は `taxolib/fluentui-system-icons-LICENSE` に置いています。表を取り込むリポジトリは、このライセンスも一緒に取り込んでください。

### 見出しや題も、例外にせず関係で判断する

ボタンの名前は決まった言葉ですが、見出しは題なので毎回違います。「📋 顔の項目と選べるもの」の 📋 は「これは一覧です」という意味です。そこで、絵文字ごとの広い意味を `kinds` に 1 つずつ書き、それを示す言葉を並べます。

```toon
kinds:
  list: 📋 一覧 | 項目 | 一覧表 | list
  heat: 🔥 熱 | 温 | 火 | heat
```

`judge` は、出ている文字を 4 つのどれかに判断します。どれも表に書いた関係による判断で、対象から外すものはありません。

| 判断 | 意味 | 例 |
|---|---|---|
| `same` | しるしそのもの | 🔥 先に温める → `switch.warm` |
| `kin` | その絵文字の広い意味の仲間（手がかりの言葉つき） | 📋 顔の項目と選べるもの → `kind.list`、手がかりは「項目」 |
| `other` | 同じ絵文字の別の意味 | ⚖️ 体重（⚖️ の広い意味は「判定」） |
| `none` | どのしるしの絵文字でもない | 🦖 恐竜 |

```python
emoji_signs.judge("📋 顔の項目と選べるもの", table)   # {"verdict": "kin", "kind": "kind.list", "cue": "項目", ...}
emoji_signs.judge("🎛", table, said="メロディの音色")    # 読み上げ名の中の言葉でも判断する
emoji_signs.edges(table)                                # [{"kind": "narrower", "source": "kind.heat", "target": "switch.warm"}, ...]
```

`edges` は、広い意味からしるしへの関係をグラフの辺として返します。形は OnTautoLogy の `check`・`reach`・`why` がそのまま読めるものです（`why(edges, "switch.warm")` は `kind.heat` にたどり着きます）。たどるのは OnTautoLogy の担当で、ここは関係を書いて渡すだけです。手がかりの言葉を増やしすぎると何でも仲間になるので、1 つの意味につき数語に留めます。

`tables` は、同じ表を行（しるしと広い意味）にして `graph:` と一緒に返します。ONTO の `table_graph(emoji_signs.tables(table))` で、しるし・絵文字・場所・広い意味の知識グラフになります。どの列が何かは `emoji-signs.toon` の先頭に1回だけ書いてあります。

### 同じ絵文字を別の意味でも使うとき（自前の絵）

絵文字は数が少ないので、意味が増えると同じ絵文字に寄ります。そのときは、区分を分けたうえで、絵文字を持ち続けるしるしを 1 つに決め、ほかのしるしには自前の小さな絵を書きます。

- **絵文字を持ち続けるしるし**: 表で最初に出てくるものです。区分は優先する順に書き、先に絵文字を使っていた仮想ワールド（`world`）を先頭に置いています。🔥 は `world.fire`、🧭 は `world.radar`、🔗 は `world.resonance` が持ちます。
- **ほかのしるしの絵**: `icons` の下に、同じ名前で 1 行で書きます。色（`rrggbb`）を並べ、`|` で区切って 8〜16 行の点を書きます。`.` は空き、`1` は 1 つ目の色です。

```toon
icons:
  switch:
    warm: f97316 fde047|...1....|..11....|..111.1.|.11211..|.112211.|.122221.|.112211.|..1111..
```

```python
emoji_signs.keeper("🔥", table)                 # "world.fire"（この絵文字を持ち続けるしるし）
emoji_signs.keeps_emoji("switch.warm", table)   # False（絵文字ではなく自前の絵を出す）
emoji_signs.icon("switch.warm", table)          # ドット絵（ironmate-pixel-grid/1）。絵がなければ None
emoji_signs.confusable(table)                   # 絵文字を共有していて絵もないしるし（いまは {}）
```

`icon` が返すのは形のデータだけです。SVG に描くのは DRAgoWing の `icon_svg` です。同じ絵を 2 つのしるしに使うことはできないので、絵どうしは形か色で必ず見分けがつきます。

## ∑ 数式の記号の表記表

`taxolib/math-notation.toon` は、数式を読む・書く全リポジトリが共有する対応表です（TOON、`taxontoy-math-notation/1`）。

- `symbols`: バックスラッシュの後に書く名前と、その文字・種類（`alpha`→α、`le`→≤、`sin`→sin、`dot`→上の点）。種類は letter・operator・relation・arrow・set・big・function・accent・layout。
- `scripts`: ふつうの文字と上付き・下付き（`3`・`³`・`₃`）。

```python
import toon_format
from taxolib import math_notation

table = math_notation.table(toon_format.decode)     # 読んで検査した表
math_notation.symbols(table, "letter")["theta"]     # "θ"
math_notation.scripts(table, "raised")["3"]          # "³"
```

`graph` には、どの列が何かを1回だけ書いてあります。ONTO の `python onto.py build taxolib/math-notation.toon --format turtle` で、同じ表が知識グラフになります。

ここが持つのは対応だけです。式の解析と描画（MathML・文字）は Ironmate の `ironlib/mathml.py` が、この表を固定 SHA の写しで読んで行います。記号を足すときはこの表に1行足します。

## 階層的・意味的類似度（共通祖先）

`taxolib.semantic_similarity.semantic_similarity` は ONTO の
`ontolib.graph_algorithms.common_ancestors`（[ONTO #84](https://github.com/myon-bioinformatics/ONTO/pull/84)、
統合 `e49ae21dba5fcdf1cdb4e2c9025c70f3d9ca7b19`）を利用します。
共通祖先の処理は `taxolib/graph_algorithms.py`（ONTO の固定の写し）を使います。引数の `graph` は ONTO の `Graph` なので、
呼び出し側は ONTO の `onto` モジュールを持っている前提です（独自のグラフ実装は持ちません）。

```python
from onto import Graph
from taxolib.semantic_similarity import semantic_similarity

graph = Graph()
for name in ("root", "A", "B", "X", "Y"):
    graph.add(name, "Concept")
for child, parent in (("A", "root"), ("B", "root"), ("X", "A"),
                      ("Y", "A"), ("X", "B"), ("Y", "B")):
    graph.link(child, "is_a", parent)
report = semantic_similarity(graph, "X", "Y", predicate="is_a",
                             information_content={"root": 0, "A": 2, "B": 3, "X": 4, "Y": 5})
```

最下位共通祖先は A・B の両方、最も情報量の多い共通祖先（MICA）は B。
例の IC は説明用の架空値であり、生物データからの推定値ではありません。
Wu–Palmer、Leacock–Chodorow（共通祖先経由の最短経路・頂点数・根の深さ1）、
Resnik、Lin、Jiang–Conrath（距離と `1/(1+d)` の類似度）を返します。
意味的類似度は系譜の血縁係数や遺伝的相同を証明しません。
IC が無いときは情報量に基づくスコアを null とし、
入力の IC は非負・有限・祖先方向に非増加であることを検査します。
共通祖先が無ければ全スコアは null、Lin の分母がゼロでも null。
DAGの深さの規約・ICの出典やコーパスは比較条件として記録してください。
参考: https://pmc.ncbi.nlm.nih.gov/articles/PMC1559652/ 。

