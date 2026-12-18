# レポート JSON の形

`scripts/render_report.py` が読む JSON の形。画像のパスは JSON のファイルからの相対パスか絶対パス。
文字列の中に HTML は書かない（すべてエスケープされる）。図だけは `svg` に SVG をそのまま入れる。
下の例の `//` のコメントは説明のためのもので、実際の JSON には書かない（書くと読めなくなる）。
JSON は Python のスクリプトで組み立てて `json.dump` で書き出すと、エスケープの誤りが起きにくい。その場合、日本語を含む 1 行が非常に長いと Python 3.9 が誤って文字コードのエラーを出すので、長い SVG の文字列は途中で改行する。

## 主張（claim）

本文の多くの欄は、文字列か「主張」のどちらでもよい。出典を付けたいときは主張にする。

```json
"主張の例": {"text": "CoBrain は揺れのカードを修正推奨タブに入れる。", "source_ids": ["cobrain"]}
```

## 全体

```json
{
  "title": "差分ビュー UI 調査",                  // <title> と見出し。他の Artifact と見分けられる名前
  "eyebrow": "UI 調査 · 2026-11-29 時点",
  "description": "一覧のカードに出る 1 文",
  "lede": ["目的と範囲を 1〜2 文", {"text": "…", "source_ids": []}],
  "meta": [{"label": "調べた製品", "value": "12"}, {"label": "載せた画面", "value": "34 枚"}],
  "palette": {                                   // 意味の色（任意）。名前を付けると凡例が出る
    "a": {"color": "#C2412A", "soft": "#FBE7E2", "name": "1 文の指摘"},
    "b": {"color": "#6A4CD4", "soft": "#ECE7FB", "name": "文書をまたぐ指摘"}
  },
  "key_findings": [                              // 結論のカード（3〜5 枚）
    {"label": "1 · 並べ方", "title": "結論を 1 行", "text": "根拠を 1〜2 文", "source_ids": ["cobrain"]}
  ],
  "decision": {                                  // 主な問いへの案（任意）
    "label": "主な問いへの案", "text": "案を 1〜3 文（解釈）", "source_ids": [],
    "link_href": "#proposal", "link_text": "画面の案"
  },
  "sections": [ ... ],                           // 下の節の型を並べる。目次は自動で作られる
  "sources": [
    {"id": "cobrain", "title": "CoBrain 機能紹介", "url": "https://cobrain.jp/features/", "note": "何の根拠か・日付"}
  ]
}
```

ID（節・出典）は英字で始まる半角英数字とハイフン。`top` `summary` `sources` `key-only` `lightbox` `toc` は使えない。

## 節の型

どの節にも `id`・`type`・`title` が要る。`toc`（目次の短い名前）と `intro`（文字列か主張、またはその配列）は任意。

### prose — 文章と図

```json
{"id": "two-kinds", "type": "prose", "title": "2 種類の指摘は形が違う", "toc": "2 種類の指摘",
 "intro": ["…"], "diagram": {"svg": "<svg …>…</svg>", "caption": "…"}, "facts": [ … ]}
```

### table — 製品の地図・早見表

```json
{"id": "map", "type": "table", "title": "調べた製品", "intro": ["列の意味を 1 文"],
 "table": {
   "caption": "任意",
   "headers": ["製品", "日本語", "2 種類を 1 画面"],
   "rows": [
     {"group": "要求の品質"},                                      // 群の見出しの行
     [{"text": "QVscribe", "bold": true}, {"text": "記載なし", "tone": "no"}, {"text": "タブで分ける", "tone": "yes", "source_ids": ["qv"]}],
     [{"text": "1 一覧の並べ方", "href": "#q1"}, "ただの文字列でもよい", "…"]
   ],
   "source_ids": []
 },
 "note": "表の下の注記（任意）"}
```

`tone` は `yes`（緑の太字）・`no`（灰色）・`part`（黄の太字）。

### question — 論点ごとの節（レポートの中心）

```json
{"id": "q1", "type": "question", "eyebrow": "論点 1", "title": "一覧の並べ方", "toc": "1 並べ方",
 "ask": "前提資料の問いをそのまま",
 "diagram": {"svg": "<svg …>型の比較図</svg>", "caption": "型の比較図の説明"},
 "baseline": [{"text": "どの製品もしていること（型ではなく前提）", "source_ids": ["cobrain", "qv"]}],
 "types": [
   {"key": "A", "name": "同じ列・重大度タブ", "text": "何をしているか（1〜2 文）", "products": "CoBrain", "source_ids": ["cobrain"]},
   {"key": "B", "name": "見方を切り替える", "text": "…", "products": "QVscribe・REUSE", "source_ids": ["qv"]}
 ],
 "notes": [{"text": "型に入らない事実（旧 UI の話、1 製品だけの珍しい工夫など）", "source_ids": []}],
 "strip": {"caption": "型ごとの代表の画面",
   "items": [{"src": "img/cobrain_01.webp", "alt": "…", "label": "A 重大度タブ · CoBrain", "note": "一言", "source_id": "cobrain"}]},
 "shots": [{"src": "img/cobrain_02.webp", "alt": "画面の説明（読み上げ用）", "product": "CoBrain", "type": "A",
            "caption": "どこを見ればよいか", "source_id": "cobrain", "narrow": false}],
 "implication": {"label": "示唆（解釈）",
   "items": ["案の文", {"text": "前提で変わる案", "depends": "誰が操作するかで変わる"}]}}
```

- 事実は **型の表** で書く。`types` の `key` は比較図の型の記号（A・B・C …）とそろえ、図・表・スクショ・示唆で同じ記号と名前を使う。
  - `baseline`: どの製品もしている定石。表の上に 1 つの枠で出る。
  - `notes`: どの型にも入らない事実。表の下に点線の枠で出る。
  - 前の版の `facts`（カード）も描けるが、型とのつながりが見えないので使わない（使うと WARN が出る）。
- スクショには `type` に型の記号を付ける。型の表の順にまとめて並び、各まとまりに「A 同じ列・重大度タブ · 3 枚」の見出しが付く。`type` の無いスクショは最後の「そのほか」に入る。表に無い記号を付けると ERROR。
- 拡大表示では、その論点のスクショ全部を型の順に ← → で移れる。
- `diagram`・`implication`・`shots`（か `strip`）が無いと WARN が出る。型に 1 枚もスクショが無いときも WARN が出る。
- `strip` は型ごとの代表の画面を 1 枚ずつ横に並べる（見比べ用）。`shots` は型ごとに大きく見せる画面と見どころ。
- `narrow: true` は縦長の画像（サイドバーなど）を低めに表示する。

### matrix — 論点×製品マトリクス

```json
{"id": "matrix", "type": "matrix", "title": "論点×製品マトリクス", "toc": "マトリクス", "caption": "押すと拡大する",
 "columns": [{"label": "1 並べ方", "href": "#q1"}, {"label": "2 箇所", "href": "#q2"}],
 "rows": [
   {"product": "CoBrain", "cells": [{"src": "img/cobrain_01.webp", "alt": "…", "label": "重大度タブ", "note": "任意"}, null]},
   {"product": "Word", "cells": ["該当なし", {"src": "…", "alt": "…", "label": "別ダイアログ"}]}
 ]}
```

セルは画像・`null`（—）・文字列のどれか。同じ画像を何度使っても、HTML には 1 回しか埋め込まれない。

### compare — 今の画面と案の対比（改善の場面）

```json
{"id": "compare", "type": "compare", "title": "今の画面と案", "intro": ["今の画面はコードから描いたワイヤーフレーム"],
 "rows": [{"title": "論点 1 · 並べ方",
   "now":  {"svg": "<svg …>今の画面</svg>", "text": "今はこうなっている（コードの根拠）"},
   "ref":  {"image": {"src": "img/qv_08.webp", "alt": "…"}, "product": "QVscribe", "text": {"text": "参考にした点", "source_ids": ["qv"]}},
   "plan": {"svg": "<svg …>案</svg>", "text": "こう直す"}}]}
```

各列は `image`・`svg`・`text` を好きに組み合わせる。列の見出しは `head` で変えられる（既定は「今の画面」「参考にした製品」「案」）。

### proposal — 画面の案

```json
{"id": "proposal", "type": "proposal", "title": "画面の案", "intro": ["…"],
 "figure": {"svg": "<svg …>…</svg>", "caption": "…", "free": true},
 "facts": [{"title": "前提 A の場合", "text": "…"}]}
```

`free: true` は図を自分の幅で表示する（横スクロールさせない）。`figure` には `svg` の代わりに `image` も使える。

### records — 製品ごとの記録（畳んで表示）

```json
{"id": "products", "type": "records", "title": "製品ごとの記録",
 "groups": [{"name": "日本語の校正", "products": [
   {"name": "CoBrain", "summary": "要求仕様書の AI レビュー",
    "fields": [{"label": "結果の見せ方", "text": "…", "source_ids": ["cobrain"]}]}]}]}
```

### list — 確かめられなかったこと・調べ方

```json
{"id": "gaps", "type": "list", "title": "確かめられなかったこと", "items": ["…", {"text": "…", "source_ids": []}],
 "note": "調べ方: …（日付）"}
```

## 拡大表示

画像を押すと、左に大きな画像、右にその説明（スクショは caption と出典、マトリクスの画像は行と列の見出しと添え書き）が出る。
同じ並び（論点の中のスクショ全部・横並び・マトリクス・対比の行）の中は、‹ › のボタンか ← → キーで前後に移れる。閉じるボタンは置かず、Esc か画像の外の暗い所を押すと閉じる。
拡大したときに説明だけで画面の見どころが分かるよう、caption は「どこを見ればよいか」を書く。

## 要点表示

右上の「要点表示」を押すと、次のように切り替わる。

| 残る | 隠れる |
|---|---|
| 結論のカード・主な問いへの案・製品の地図・早見表・各論点の定石と型の表と注・示唆・論点×製品マトリクス・今の画面と案の対比・画面の案・確かめられなかったこと・出典 | 型の比較図・型ごとの代表の画面の横並び・型ごとのスクショ・製品ごとの記録 |

要点表示でも話が通るように、型の表と示唆だけで結論が分かるように書く。

## 描画と検査

```bash
python3 <スキルのフォルダ>/scripts/render_report.py report.json out --force
```

- `ERROR:` — JSON の誤り（出典 ID が無い、画像が無い、列の数が合わないなど）。直して再実行。
- `WARN:` — 論点に図・示唆・スクショが無い、使っていない出典がある、大きな画像がある。意図したものでなければ直す。
- `VERIFY: FAILED` — ページ内リンク切れ、外部の読み込み、16MB 超えなど。直すまで出さない。
- 見た目は検査されない。ブラウザで 1 回開いて確かめる。
