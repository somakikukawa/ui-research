# ui-research

似た製品の UI を論点ごとに比べ、実際の画面のスクショ・型の比較図・論点×製品マトリクス・示唆を載せた 1 つの HTML レポートにするスキルです。Agent Skills 形式で、Codex と Claude Code で使えます。

画面を作る・直す・決める前に「他の製品はどう見せているか」を、文字の説明ではなく画面で見比べられるようにします。

## 使う場面

| 場面 | 例 |
|---|---|
| 新機能の画面を考える前 | 「要求の版の差分を見る画面を作る前に、Word の比較や GitHub の差分の UI を調べて」 |
| 既存画面の改善 | 「今の一覧画面の改善点を、似たツールと見比べて探して」（自社の画面はリポジトリ・Figma・スクショで渡す） |
| 1 つの UI パターンの深掘り | 「一括操作の UI を A/B/Cのアプリ で比べて」 |
| 社内向けの提案・共有資料 | 「他社はこうしている、をチームに見せる資料を作って」 |

「UI を調べて」「競合の画面を比べて」などの依頼で使えます。

## できあがるもの

画像を埋め込んだ 1 つの HTML ファイルです。ブラウザで直接開けます。

- 結論のカードと、主な問いへの案
- 製品の地図・論点の早見表
- 論点ごとに: 型の比較図（SVG）→ 型の表（定石・型・型に入らない事実）→ 型ごとの代表の画面 → 型ごとにまとめたスクショ → 示唆
- 論点×製品マトリクス、今の画面と案の対比（改善の場面）、画面の案
- 製品ごとの記録、確かめられなかったこと、出典（本文の近くに番号で引用）
- 画像を押すと、説明と一緒に拡大し、← → で前後に移れる
- 「要点表示」で、結論・表・マトリクス・画面の案だけにできる

## 入れ方

### Codex

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/somakikukawa/ui-research.git ~/.agents/skills/ui-research
```

Codex CLI では `$ui-research` で指定できます。

### Claude Code

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/somakikukawa/ui-research.git ~/.claude/skills/ui-research
```

Claude Code では `/ui-research` で指定できます。

## 必要なもの

- Bash（画像の準備スクリプト）
- Python 3.9 以上（描画スクリプト。追加のパッケージは不要）
- 画像の変換に `cwebp`、`magick`（ImageMagick）、`sips`（macOS）のどれか。無ければ元の画像のまま埋め込む
- 調査には Web 検索・ページの閲覧・画像の保存と表示が使える環境。サブエージェントは任意

## 中身

```
SKILL.md                    手順と、場面ごとに変わる所
references/
  brief.md                  前提資料のひな形と、無いときの質問
  collecting.md             群の分け方、サブエージェントへの依頼文、画像の集め方
  own-screens.md            自社の画面の受け取り方（リポジトリ・Figma・スクショ）
  diagrams.md               型の比較図（SVG）の描き方と色の約束
  report-json.md            レポートの JSON の形
assets/report/              レポートの CSS と JavaScript
scripts/
  prepare_images.sh         画像を WebP（長辺 1600px）にそろえる
  render_report.py          JSON → 画像を埋め込んだ 1 つの HTML ＋ 構造の検査
evals/                      調査課題と採点基準
```

## レポートを描く

```bash
bash scripts/prepare_images.sh <集めた画像のフォルダ> <出力フォルダ>
python3 scripts/render_report.py report.json out --force
```

`render_report.py` は出典 ID・画像・ページ内リンク・外部の読み込み・大きさ（16MB 以下）を検査し、論点に図・示唆・スクショが無ければ WARN を出します。見た目と操作は検査しないので、ブラウザで 1 回開いて確かめます。
