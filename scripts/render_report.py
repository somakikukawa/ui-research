#!/usr/bin/env python3
"""ui-research のレポート JSON を、画像を埋め込んだ 1 つの HTML にする。

使い方:
    python3 render_report.py <report.json> <出力フォルダ> [--force]

出力は <出力フォルダ>/report.html の 1 ファイル。<title> から始まる断片の形で、
Artifact としてそのまま公開でき、ブラウザで直接開いても表示できる。
JSON の形は references/report-json.md を参照。
"""

import argparse
import base64
import html
import json
import mimetypes
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSET_DIR = SKILL_DIR / "assets" / "report"
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
RESERVED = {"top", "summary", "sources", "key-only", "lightbox", "toc"}
MAX_BYTES = 16 * 1024 * 1024
FONT_LINK = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=BIZ+UDPGothic:wght@400;700'
    '&family=Zen+Kaku+Gothic+New:wght@700;900&family=JetBrains+Mono:wght@400;600&display=swap">'
)


class ReportError(ValueError):
    pass


def esc(value):
    return html.escape(str(value), quote=True)


def text_of(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ReportError(f"{field} は空でない文字列にする")
    return value.strip()


class Renderer:
    def __init__(self, data, base_dir):
        self.data = data
        self.base = base_dir
        self.images = {}  # 解決したパス -> 画像 ID
        self.warnings = []
        self.sources = {}
        self.used_sources = set()
        for i, s in enumerate(data.get("sources", []), 1):
            sid = text_of(s.get("id"), f"sources[{i - 1}].id")
            if not ID_RE.fullmatch(sid) or sid in RESERVED:
                raise ReportError(f"出典 ID が不正: {sid}")
            if sid in self.sources:
                raise ReportError(f"出典 ID が重複: {sid}")
            text_of(s.get("title"), f"sources[{i - 1}].title")
            self.sources[sid] = {"n": i, **s}

    # ---------- 部品 ----------
    def cite(self, ids):
        out = []
        for sid in ids or []:
            if sid not in self.sources:
                raise ReportError(f"未定義の出典 ID: {sid}")
            self.used_sources.add(sid)
            s = self.sources[sid]
            note = s.get("note") or s.get("title")
            out.append(f'<a class="cite" href="#src-{esc(sid)}" title="{esc(note)}">[{s["n"]}]</a>')
        return f'<span class="cites">{"".join(out)}</span>' if out else ""

    def claim(self, value, field):
        if isinstance(value, str):
            return esc(text_of(value, field))
        if isinstance(value, dict):
            return esc(text_of(value.get("text"), field + ".text")) + self.cite(value.get("source_ids"))
        raise ReportError(f"{field} は文字列か {{text, source_ids}} にする")

    def img(self, obj, field, title=None):
        src = text_of(obj.get("src"), field + ".src")
        alt = text_of(obj.get("alt"), field + ".alt")
        path = Path(src)
        if not path.is_absolute():
            path = (self.base / path).resolve()
        if not path.is_file():
            raise ReportError(f"画像が見つからない: {path}")
        title_attr = f' data-title="{esc(title)}"' if title else ""
        if path in self.images:
            iid = self.images[path]
            tag = f'<img data-img-ref="{iid}" alt="{esc(alt)}">'
        else:
            iid = f"i{len(self.images) + 1}"
            self.images[path] = iid
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if path.stat().st_size > 2 * 1024 * 1024:
                self.warnings.append(f"大きな画像（2MB 超）: {path.name}。prepare_images.sh で縮める")
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            tag = f'<img data-img-id="{iid}" src="data:{mime};base64,{data}" alt="{esc(alt)}">'
        return f'<button type="button" class="zoom" aria-label="{esc(alt)}を拡大"{title_attr}>{tag}</button>'

    def svg(self, markup, field):
        markup = text_of(markup, field)
        if not markup.lstrip().startswith("<svg"):
            raise ReportError(f"{field} は <svg で始める")
        low = markup.lower()
        for bad in ("<script", "foreignobject", "javascript:"):
            if bad in low:
                raise ReportError(f"{field} に使えない要素がある: {bad}")
        if re.search(r"\son[a-z]+\s*=", low) or re.search(r'href\s*=\s*"https?:', low):
            raise ReportError(f"{field} にイベント属性か外部リンクがある")
        if "aria-label" not in low:
            self.warnings.append(f"{field}: <svg> に role=\"img\" と aria-label を付ける")
        return markup

    def figure_diagram(self, d, field, detail=True):
        """detail=True の図は要点表示で隠れる。画面の案の図は要点表示でも残す。"""
        if not d:
            return ""
        cls = "diagram" + (" detail" if detail else "") + (" free" if d.get("free") else "")
        cap = f"<figcaption>{self.claim(d['caption'], field + '.caption')}</figcaption>" if d.get("caption") else ""
        if d.get("svg"):
            body = f'<div class="scroll">{self.svg(d["svg"], field + ".svg")}</div>'
        elif d.get("image"):
            body = self.img(d["image"], field + ".image")
        else:
            raise ReportError(f"{field} には svg か image が要る")
        return f'<figure class="{cls}">{body}{cap}</figure>'

    def intro(self, sec, field):
        items = sec.get("intro") or []
        if isinstance(items, (str, dict)):
            items = [items]
        if not items:
            return ""
        ps = "".join(f"<p>{self.claim(x, f'{field}.intro[{i}]')}</p>" for i, x in enumerate(items))
        return f'<div class="prose">{ps}</div>'

    def facts(self, facts, field):
        if not facts:
            return ""
        cards = []
        for i, f in enumerate(facts):
            f_field = f"{field}.facts[{i}]"
            h = f"<h3>{esc(text_of(f['title'], f_field + '.title'))}</h3>" if f.get("title") else ""
            body = esc(text_of(f.get("text"), f_field + ".text")) + self.cite(f.get("source_ids"))
            cards.append(f'<div class="fact">{h}<p>{body}</p></div>')
        return f'<div class="facts">{"".join(cards)}</div>'

    def shot(self, s, field, type_label=None):
        prod = esc(text_of(s.get("product"), field + ".product"))
        cap = self.claim(s.get("caption"), field + ".caption")
        src = ""
        if s.get("source_id"):
            src = f'<span class="src">出典 {self.cite([s["source_id"]])} {esc(self.sources[s["source_id"]]["title"])}</span>'
        chip = f'<span class="tchip">型 {esc(type_label)}</span>' if type_label else ""
        cls = "shot narrow" if s.get("narrow") else "shot"
        return f'<figure class="{cls}">{self.img(s, field, s.get("product"))}<figcaption>{chip}<span class="prod">{prod}</span>{cap}{src}</figcaption></figure>'

    def types_block(self, sec, field):
        """型の表。上に全製品の定石（baseline）、下に型に入らない事実（notes）。"""
        parts = []
        base = sec.get("baseline") or []
        if isinstance(base, (str, dict)):
            base = [base]
        if base:
            items = "".join(f"<li>{self.claim(b, f'{field}.baseline[{i}]')}</li>" for i, b in enumerate(base))
            parts.append(f'<div class="baseline"><span class="lbl">どの製品も</span><ul class="list">{items}</ul></div>')
        types = sec.get("types") or []
        if types:
            rows = []
            for i, t in enumerate(types):
                tf = f"{field}.types[{i}]"
                key = esc(text_of(t.get("key"), tf + ".key"))
                name = esc(text_of(t.get("name"), tf + ".name"))
                text = esc(text_of(t.get("text"), tf + ".text"))
                prods = esc(t.get("products") or "")
                rows.append(f'<tr><td class="tkeycell"><span class="tkey">{key}</span></td><th scope="row">{name}</th>'
                            f'<td>{text}</td><td class="tprod">{prods}</td><td class="tsrc">{self.cite(t.get("source_ids"))}</td></tr>')
            parts.append('<div class="tablewrap typetable"><table><thead><tr><th></th><th>型</th><th>何をしているか</th><th>製品</th><th>出典</th></tr></thead>'
                         f'<tbody>{"".join(rows)}</tbody></table></div>')
        notes = sec.get("notes") or []
        if isinstance(notes, (str, dict)):
            notes = [notes]
        if notes:
            items = "".join(f"<li>{self.claim(n, f'{field}.notes[{i}]')}</li>" for i, n in enumerate(notes))
            parts.append(f'<div class="typenotes"><span class="lbl">型に入らない事実</span><ul class="list">{items}</ul></div>')
        return "".join(parts)

    def shot_groups(self, sec, field):
        """スクショを型ごとにまとめる。型の無いスクショは最後の「そのほか」に置く。"""
        shots = sec.get("shots") or []
        if not shots:
            return ""
        types = sec.get("types") or []
        if not types:
            return '<div class="shots detail">' + "".join(self.shot(s, f"{field}.shots[{i}]") for i, s in enumerate(shots)) + "</div>"
        keys = [t["key"] for t in types]
        groups = {k: [] for k in keys}
        other = []
        for i, s in enumerate(shots):
            k = s.get("type")
            if k is None:
                other.append((i, s))
            elif k in groups:
                groups[k].append((i, s))
            else:
                raise ReportError(f"{field}.shots[{i}].type「{k}」が types に無い")
        out = []
        for t in types:
            items = groups[t["key"]]
            if not items:
                self.warnings.append(f"{sec.get('id')}: 型 {t['key']} のスクショが無い")
                continue
            label = f'{t["key"]} {t["name"]}'
            figs = "".join(self.shot(s, f"{field}.shots[{i}]", label) for i, s in items)
            out.append(f'<div class="shotgroup"><h3 class="tgroup"><span class="tkey">{esc(t["key"])}</span>{esc(t["name"])}'
                       f'<span class="muted small">{len(items)} 枚</span></h3><div class="shots">{figs}</div></div>')
        if other:
            figs = "".join(self.shot(s, f"{field}.shots[{i}]") for i, s in other)
            out.append(f'<div class="shotgroup"><h3 class="tgroup">そのほか<span class="muted small">{len(other)} 枚</span></h3><div class="shots">{figs}</div></div>')
        return '<div class="shotgroups detail">' + "".join(out) + "</div>"

    def thumb(self, t, field):
        if t is None:
            return '<div class="thumb none">—</div>'
        if isinstance(t, str):
            return f'<div class="thumb none">{esc(t)}</div>'
        lbl = f'<span class="lbl">{esc(t["label"])}</span>' if t.get("label") else ""
        note = f'<span class="note">{esc(t["note"])}{self.cite([t["source_id"]] if t.get("source_id") else [])}</span>' if t.get("note") else ""
        return f'<div class="thumb">{self.img(t, field, t.get("label"))}{lbl}{note}</div>'

    def table(self, t, field):
        headers = t.get("headers")
        if not isinstance(headers, list) or not headers:
            raise ReportError(f"{field}.headers が要る")
        cap = f"<caption>{esc(t['caption'])}</caption>" if t.get("caption") else ""
        head = "".join(f"<th>{esc(h)}</th>" for h in headers)
        rows = []
        for r_i, row in enumerate(t.get("rows", [])):
            if isinstance(row, dict) and row.get("group"):
                rows.append(f'<tr><td class="group" colspan="{len(headers)}">{esc(row["group"])}</td></tr>')
                continue
            if not isinstance(row, list) or len(row) != len(headers):
                raise ReportError(f"{field}.rows[{r_i}] の列の数が見出しと合わない")
            cells = []
            for c in row:
                if isinstance(c, dict):
                    inner = esc(c.get("text", ""))
                    if c.get("bold"):
                        inner = f"<b>{inner}</b>"
                    if c.get("href"):
                        inner = f'<a href="{esc(c["href"])}">{inner}</a>'
                    inner += self.cite(c.get("source_ids"))
                    tone = c.get("tone")
                    cls = f' class="{esc(tone)}"' if tone in ("yes", "no", "part") else ""
                    cells.append(f"<td{cls}>{inner}</td>")
                else:
                    cells.append(f"<td>{esc(c)}</td>")
            rows.append("<tr>" + "".join(cells) + "</tr>")
        refs = f'<p class="small muted">出典 {self.cite(t.get("source_ids"))}</p>' if t.get("source_ids") else ""
        return f'<div class="tablewrap"><table>{cap}<thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>{refs}'

    def implication(self, imp, field):
        if not imp:
            return ""
        items = []
        for i, it in enumerate(imp.get("items", [])):
            if isinstance(it, dict):
                tag = f'<span class="tag">{esc(it["depends"])}</span>' if it.get("depends") else ""
                items.append(f"<li>{tag}{self.claim(it, f'{field}.items[{i}]')}</li>")
            else:
                items.append(f"<li>{esc(text_of(it, f'{field}.items[{i}]'))}</li>")
        lbl = esc(imp.get("label") or "示唆（解釈）")
        return f'<div class="implication"><span class="lbl">{lbl}</span><ul class="list">{"".join(items)}</ul></div>'

    def compare_col(self, col, kind, head, field):
        if not col:
            return f'<div class="ccol {kind}"><span class="head">{head}</span><p class="muted">—</p></div>'
        parts = [f'<span class="head">{esc(col.get("head") or head)}</span>']
        if col.get("image"):
            parts.append(self.img(col["image"], field + ".image", col.get("product") or head))
        if col.get("svg"):
            parts.append(f'<div class="svgbox">{self.svg(col["svg"], field + ".svg")}</div>')
        if col.get("text"):
            parts.append(f"<p>{self.claim(col['text'], field + '.text')}</p>")
        return f'<div class="ccol {kind}">{"".join(parts)}</div>'

    # ---------- 節 ----------
    def section(self, sec, idx):
        field = f"sections[{idx}]"
        sid = text_of(sec.get("id"), field + ".id")
        if not ID_RE.fullmatch(sid) or sid in RESERVED:
            raise ReportError(f"{field}.id が不正: {sid}")
        kind = sec.get("type", "prose")
        title = esc(text_of(sec.get("title"), field + ".title"))
        eyebrow = f'<p class="eyebrow">{esc(sec["eyebrow"])}</p>' if sec.get("eyebrow") else ""
        ask = f'<p class="ask">{esc(sec["ask"])}</p>' if sec.get("ask") else ""
        if kind == "question" or sec.get("eyebrow"):
            head = f'<div class="qhead">{eyebrow}<h2>{title}</h2>{ask}</div>'
        else:
            head = f"<h2>{title}</h2>"
        body = [self.intro(sec, field)]

        if kind == "prose":
            body.append(self.figure_diagram(sec.get("diagram"), field + ".diagram"))
            body.append(self.facts(sec.get("facts"), field))
        elif kind == "table":
            body.append(self.table(sec.get("table") or {}, field + ".table"))
            if sec.get("note"):
                body.append(f'<p class="small muted">{self.claim(sec["note"], field + ".note")}</p>')
        elif kind == "question":
            if not sec.get("diagram"):
                self.warnings.append(f"{sid}: 型の比較図（diagram）が無い")
            if not sec.get("implication"):
                self.warnings.append(f"{sid}: 示唆（implication）が無い")
            if not sec.get("shots") and not sec.get("strip"):
                self.warnings.append(f"{sid}: スクショ（shots / strip）が無い")
            if sec.get("facts") and not sec.get("types"):
                self.warnings.append(f"{sid}: 事実を facts のカードで書いている。型ごとの表（types）にすると図と見比べやすい")
            body.append(self.figure_diagram(sec.get("diagram"), field + ".diagram"))
            body.append(self.types_block(sec, field))
            body.append(self.facts(sec.get("facts"), field))
            strip = sec.get("strip")
            if strip:
                thumbs = "".join(self.thumb(t, f"{field}.strip.items[{i}]") for i, t in enumerate(strip.get("items", [])))
                cap = f'<p class="small muted">{esc(strip["caption"])}</p>' if strip.get("caption") else ""
                body.append(f'<div class="detail">{cap}<div class="strip">{thumbs}</div></div>')
            body.append(self.shot_groups(sec, field))
            body.append(self.implication(sec.get("implication"), field + ".implication"))
        elif kind == "matrix":
            cols = sec.get("columns") or []
            heads = ['<th class="rowh">製品</th>']
            for c in cols:
                label = esc(c["label"] if isinstance(c, dict) else c)
                if isinstance(c, dict) and c.get("href"):
                    label = f'<a href="{esc(c["href"])}">{label}</a>'
                heads.append(f"<th>{label}</th>")
            head_cells = "".join(heads)
            rows = []
            for r_i, row in enumerate(sec.get("rows", [])):
                cells = row.get("cells", [])
                if len(cells) != len(cols):
                    raise ReportError(f"{field}.rows[{r_i}] のセルの数が列と合わない")
                tds = "".join(f"<td>{self.thumb(c, f'{field}.rows[{r_i}].cells[{c_i}]')}</td>" for c_i, c in enumerate(cells))
                rows.append(f'<tr><th class="rowh">{esc(row["product"])}</th>{tds}</tr>')
            cap = f"<caption>{esc(sec['caption'])}</caption>" if sec.get("caption") else ""
            body.append(f'<div class="matrix"><table>{cap}<thead><tr>{head_cells}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
        elif kind == "compare":
            rows = []
            for r_i, row in enumerate(sec.get("rows", [])):
                rf = f"{field}.rows[{r_i}]"
                cols = (self.compare_col(row.get("now"), "now", "今の画面", rf + ".now")
                        + self.compare_col(row.get("ref"), "ref", "参考にした製品", rf + ".ref")
                        + self.compare_col(row.get("plan"), "plan", "案", rf + ".plan"))
                rows.append(f'<div class="crow"><h3>{esc(text_of(row.get("title"), rf + ".title"))}</h3><div class="ccols">{cols}</div></div>')
            body.append('<div class="compare">' + "".join(rows) + "</div>")
        elif kind == "proposal":
            body.append(self.figure_diagram(sec.get("figure"), field + ".figure", detail=False))
            body.append(self.facts(sec.get("facts"), field))
        elif kind == "records":
            groups = []
            for g_i, g in enumerate(sec.get("groups", [])):
                items = []
                for p_i, p in enumerate(g.get("products", [])):
                    pf = f"{field}.groups[{g_i}].products[{p_i}]"
                    dl = "".join(
                        f"<dt>{esc(f['label'])}</dt><dd>{self.claim(f, pf + '.fields')}</dd>" for f in p.get("fields", []))
                    sub = f"<span>{esc(p['summary'])}</span>" if p.get("summary") else ""
                    items.append(f'<details class="prod"><summary><b>{esc(text_of(p.get("name"), pf + ".name"))}</b>{sub}</summary><dl>{dl}</dl></details>')
                gh = f'<p class="group-h">{esc(g["name"])}</p>' if g.get("name") else ""
                groups.append(gh + "".join(items))
            body.append('<div class="prodgrid detail">' + "".join(groups) + "</div>")
        elif kind == "list":
            items = "".join(f"<li>{self.claim(x, f'{field}.items[{i}]')}</li>" for i, x in enumerate(sec.get("items", [])))
            body.append(f'<ul class="list">{items}</ul>')
            if sec.get("note"):
                body.append(f'<p class="small muted">{self.claim(sec["note"], field + ".note")}</p>')
        else:
            raise ReportError(f"{field}.type が不明: {kind}")
        return sid, sec.get("toc") or sec.get("title"), f'<section class="sec" id="{esc(sid)}">{head}{"".join(body)}</section>'

    # ---------- 全体 ----------
    def render(self):
        d = self.data
        title = text_of(d.get("title"), "title")
        palette_css = ""
        legend = ""
        pal = d.get("palette") or {}
        if pal:
            decl, chips = [], []
            for key in ("a", "b", "c", "d"):
                if key in pal:
                    p = pal[key]
                    if p.get("color"):
                        decl.append(f"--{key}:{p['color']}")
                    if p.get("soft"):
                        decl.append(f"--{key}-soft:{p['soft']}")
                    if p.get("name"):
                        chips.append(f'<span><b style="color:var(--{key})">■</b> {esc(p["name"])}</span>')
            if decl:
                palette_css = ":root{" + ";".join(decl) + "}"
            if chips:
                legend = '<div class="meta">' + "".join(chips) + "</div>"

        lede = d.get("lede") or []
        if isinstance(lede, (str, dict)):
            lede = [lede]
        lede_html = "".join(f"<p>{self.claim(x, f'lede[{i}]')}</p>" for i, x in enumerate(lede))
        meta = "".join(f"<span>{esc(m['label'])} <b>{esc(m['value'])}</b></span>" for m in d.get("meta", []))

        keys = []
        for i, k in enumerate(d.get("key_findings", [])):
            n = f'<span class="n">{esc(k["label"])}</span>' if k.get("label") else ""
            keys.append(f'<div class="key">{n}<h3>{esc(text_of(k.get("title"), f"key_findings[{i}].title"))}</h3>'
                        f'<p>{esc(text_of(k.get("text"), f"key_findings[{i}].text"))}{self.cite(k.get("source_ids"))}</p></div>')
        dec = d.get("decision")
        dec_html = ""
        if dec:
            link = f' <a href="{esc(dec["link_href"])}">{esc(dec.get("link_text") or "詳しく")}</a>' if dec.get("link_href") else ""
            dec_html = (f'<div class="decision"><span class="lbl">{esc(dec.get("label") or "主な問いへの案")}</span>'
                        f'<p>{self.claim(dec, "decision")}{link}</p></div>')

        sections, toc = [], []
        seen = set()
        for i, sec in enumerate(d.get("sections", [])):
            sid, label, markup = self.section(sec, i)
            if sid in seen:
                raise ReportError(f"節の ID が重複: {sid}")
            seen.add(sid)
            sections.append(markup)
            toc.append(f'<a href="#{esc(sid)}">{esc(label)}</a>')

        src_items = []
        for sid, s in self.sources.items():
            if sid not in self.used_sources:
                self.warnings.append(f"本文で使っていない出典: {sid}")
            url = s.get("url")
            t = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(s["title"])}</a>' if url else esc(s["title"])
            note = f' <span class="note">{esc(s["note"])}</span>' if s.get("note") else ""
            src_items.append(f'<li id="src-{esc(sid)}">{t}{note}</li>')
        if src_items:
            toc.append('<a href="#sources">出典</a>')
        sources_html = (f'<section class="sec" id="sources"><h2>出典</h2><ol class="sources">{"".join(src_items)}</ol></section>'
                        if src_items else "")

        css = (ASSET_DIR / "report.css").read_text(encoding="utf-8")
        js = (ASSET_DIR / "report.js").read_text(encoding="utf-8")
        eyebrow = f'<p class="eyebrow">{esc(d["eyebrow"])}</p>' if d.get("eyebrow") else ""
        return f"""<title>{esc(title)}</title>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<meta name="description" content="{esc(d.get('description') or title)}">
{FONT_LINK}
<style>
{css}
{palette_css}
</style>
<div class="wrap">
<header class="top" id="top">
  {eyebrow}
  <h1>{esc(title)}</h1>
  <div class="prose">{lede_html}</div>
  <div class="toolbar"><div class="meta">{meta}</div>
  <button type="button" class="switch" id="key-only" role="switch" aria-checked="false"><span class="knob"></span><span>要点表示<br><span class="sub">結論・表・マトリクス・画面の案だけ</span></span></button></div>
  {legend}
</header>
<section class="sec" id="summary" style="gap:16px">
  <h2>結論</h2>
  <div class="keys">{"".join(keys)}</div>
  {dec_html}
  <nav class="toc" id="toc" aria-label="目次">{"".join(toc)}</nav>
</section>
{"".join(sections)}
{sources_html}
</div>
<div id="lightbox" hidden role="dialog" aria-modal="true" aria-label="画像の拡大表示" tabindex="-1">
  <div class="lb-stage"><button type="button" class="lb-nav prev" aria-label="前の画像">‹</button><img alt=""><button type="button" class="lb-nav next" aria-label="次の画像">›</button></div>
  <aside class="lb-info"><div class="lb-head"><span class="lb-count"></span></div>
  <div class="lb-cap"></div><p class="lb-keys">← → で前後の画像 · Esc か画像の外を押すと閉じる</p></aside>
</div>
<script>
{js}
</script>
"""


def verify(markup, renderer):
    problems = []
    ids = set(re.findall(r'id="([^"]+)"', markup))
    for anchor in sorted(set(re.findall(r'href="#([^"]+)"', markup))):
        if anchor not in ids:
            problems.append(f"ページ内リンクの行き先が無い: #{anchor}")
    for tag in re.findall(r"<script[^>]*\bsrc=[^>]*>", markup):
        problems.append(f"外部のスクリプトを読んでいる: {tag[:80]}")
    for tag in re.findall(r'<link[^>]*rel="stylesheet"[^>]*>', markup):
        if "fonts.googleapis.com" not in tag:
            problems.append(f"外部のスタイルシートを読んでいる: {tag[:80]}")
    for ref in set(re.findall(r'data-img-ref="([^"]+)"', markup)):
        if f'data-img-id="{ref}"' not in markup:
            problems.append(f"画像の参照先が無い: {ref}")
    if re.search(r'<img[^>]+src="(?!data:)', markup):
        problems.append("埋め込まれていない画像がある（src が data: でない）")
    size = len(markup.encode("utf-8"))
    if size > MAX_BYTES:
        problems.append(f"HTML が 16MB を超えている: {size / 1024 / 1024:.1f}MB")
    return problems, size


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--force", action="store_true", help="既にある report.html を上書きする")
    args = ap.parse_args()
    src = args.input.resolve()
    out_dir = args.output.resolve()
    out = out_dir / "report.html"
    if out.exists() and not args.force:
        ap.error(f"{out} が既にある。上書きするなら --force")
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
        r = Renderer(data, src.parent)
        markup = r.render()
    except (OSError, json.JSONDecodeError, ReportError, KeyError, TypeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        raise SystemExit(2)
    out_dir.mkdir(parents=True, exist_ok=True)
    out.write_text(markup, encoding="utf-8")
    problems, size = verify(markup, r)
    print(out)
    print(f"INFO: 画像 {len(r.images)} 枚を埋め込み、{size / 1024 / 1024:.1f}MB")
    for w in r.warnings:
        print(f"WARN: {w}")
    if problems:
        print("VERIFY: FAILED", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        raise SystemExit(1)
    print("VERIFY: 構造の検査は通った（出典・画像・ページ内リンク・外部読み込み・サイズ）。")
    print("VERIFY: 見た目と操作は検査していない。ブラウザで 1 回開いて確かめる。")


if __name__ == "__main__":
    main()
