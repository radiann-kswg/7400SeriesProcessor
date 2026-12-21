"""配線図集と同じ順で、設計書 8 章から確認票を組む。"""
from collections import Counter
from html import escape
import json
from pathlib import Path
import re

# 版 A の図面照合 94 項目と出力レジスタの別枠。紙と PDF フォームで共用する。
EXPECTED = {"資料": 80, "実測": 13, "向き": 1, "補足": 5}

# この別冊だけに適用。紙でも確認方法が区別できるよう、色と文字を併用する。
CSS = """
.cover-note { white-space: pre-line; border-left: 1mm solid #1d5fc4; padding: 2mm 5mm;
  margin-top: 10mm; font-size: 10pt; color: #24384c; }
.toc { counter-reset: sheet 2; }
.toc-h::after { counter-increment: sheet; content: "p. " counter(sheet);
  float: right; font: 10pt Consolas,monospace; color: #475d73; }
.sheet { height: 219mm; display: flex; flex-direction: column; }
.sheet .trail { margin: 0 0 5mm; padding: 3mm 4mm; border-left: 1.1mm solid #1d5fc4;
  background: #f1f5f9; font-size: 9.5pt; line-height: 1.55; }
.trail b { color: #174e99; margin-right: 3mm; }
.sheet table { width: 100%; font-size: 10pt; line-height: 1.5; table-layout: fixed; }
.sheet th, .sheet td { padding: 2.2mm 1.6mm; vertical-align: middle; }
.sheet th { background: #203448; color: white; }
.sheet :is(td,th):not(:last-child) { text-align: center; }
.sheet :is(td,th):first-child { width: 10mm; }
.sheet :is(td,th):nth-child(2) { width: 9mm; }
.sheet :is(td,th):nth-child(3) { width: 13mm; }
.sheet td:nth-child(2) { font: bold 9pt Consolas, monospace; color: #4a5665; }
.sheet td:nth-child(3) { font-size: 9pt; font-weight: 700; color: #24517c; }
.sheet td.later { color: #7c450b; background: #fff5db; }
.sheet .tick { display: block; box-sizing: border-box; width: 4.8mm; height: 4.8mm;
  border: .35mm solid #516579; margin: auto; }
.sheet.dense table { font-size: 9.5pt; line-height: 1.43; }
.sheet.dense td { padding-block: 1.35mm; }
.sheet aside { padding: 3mm 0; font-size: 9.5pt; }
.sheet aside b { margin-right: 3mm; color: #174e99; }
.sheet .date { display: inline-block; width: 38mm; border-bottom: .25mm solid #aebac5; }
.sheet .record { margin-top: auto; padding-top: 2mm; break-inside: avoid; }
.sheet .record header { border-top: .45mm solid #203448; padding-top: 3mm;
  display: flex; justify-content: space-between; font-size: 9.5pt; }
.sheet .record div { height: 9mm; border-bottom: .25mm solid #aebac5; }
.sheet .record footer { margin-top: 3mm; display: flex; justify-content: space-between;
  font-size: 8.5pt; color: #475d73; }
.sheet footer a { color: #174e99; font-weight: 700; }
"""

def chapters(config, repo_path, expand_include):
    """項目は設計書、実測待ちと未確認の区分は対応する版の図面照合記録から取る。"""
    wiring = json.loads(repo_path(config["source"]).read_text(encoding="utf-8"))
    parts, totals = [], Counter()
    for page, ch in enumerate(wiring["chapters"], 3):
        card = Path(ch["schematic"]).stem
        num = ch["num"]
        if int(num) != page - 2:
            raise ValueError(f"{card} の図番号と掲載順を確認")
        # 再点検用の印刷欄は空欄。確認済みの項目も元の順と項番で載せる。
        block = expand_include(f'hw/cards/{card}/DESIGN.md section="## 8."', set())
        items = re.findall(r"^- \[[ xX]\] (.+)$", block, re.MULTILINE)
        hint = ""
        if card == "reg8_574":
            kinds = ["補足"] * len(items)
            history = expand_include(f'{config["supplement"]} section="## 確認範囲"', set())
            hint = f'<aside><b>確認範囲</b>{escape(history)}</aside>'
        else:
            table = expand_include(f'{config["review"]} section="### [{card}]" table=1', set())
            kinds = []
            for i, line in enumerate(table.splitlines()[2:], 1):
                _, number, state, detail = line.split("|", 3)
                if int(number) != i:
                    raise ValueError(f"{card} の照合順を確認")
                kinds.append({"一致": "資料", "実測待ち": "実測", "未確認": "向き"}[state.strip()])
                if i == config["detail"].get(card):
                    hint = f'<aside><b>項 {i:02} の手がかり</b>{escape(detail.rstrip("|").strip())}</aside>'
        rows = []
        for i, (line, kind) in enumerate(zip(items, kinds, strict=True), 1):
            # 印刷ではリンク先のパスを出さず、ピン情報と出典は残す。
            item = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
            item = item.replace("`", "").replace("R/W̄", "R/W（W は負論理）")
            late = ' class="later"' if kind in ("向き", "実測") else ""
            rows.append(f'<tr><td><span class="tick"></span></td><td>{i:02}</td>'
                        f'<td{late}>{kind}</td><td>{escape(item)}</td></tr>')
        totals.update(kinds)
        dense = len(items) >= 9
        origin = f"{card}　設計書 8 章の項番に対応"
        body = (
            f'<div class="sheet{" dense" if dense else ""}">'
            f'<div class="trail"><b>{escape(ch["example"])}</b>{escape(ch["note"])}</div>'
            '<table><thead><tr><th>確認</th><th>項</th><th>方法</th><th>照合する箇所と条件</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>{hint}'
            '<div class="record"><header><b>記録　｜　項番・保留理由・再確認の条件</b>'
            '<span>確認日　<span class="date">　</span></span></header>'
            + '<div></div>' * (2 if dense else 6 if len(items) <= 5 else 4) +
            f'<footer><span>{escape(origin)}</span><a href="#contents">目次に戻る</a></footer></div></div>')
        label = f'配線図集　図 {num}　/　p. {page}　　{card}'
        parts.append((num, ch["title"], label, body, False))
    if totals != EXPECTED:
        raise ValueError(f"版 A の項目数が変化。照合記録と表紙の更新を確認 {totals}")
    return parts


def add_fields(path):
    """新しく組んだ印刷版の四角と日付の線にだけ PDF フォームを重ねる。"""
    import pymupdf as pdf

    with pdf.open(path) as doc:
        if doc.is_form_pdf or len(doc) != 17 or "7400sCCP8 配線チェックリスト" not in doc[0].get_text():
            raise ValueError("未記入の版 A の印刷用チェックリストを指定してください")
        count = 0
        for i in range(2, len(doc)):
            page = doc[i]
            shapes = page.get_drawings()
            boxes = sorted((d["rect"] for d in shapes if d["type"] == "s" and
                            50 < d["rect"].x0 < 65 and 11 < d["rect"].width < 15 and
                            11 < d["rect"].height < 15), key=lambda r: r.y0)
            if not boxes or not page.search_for("確認日"):
                raise ValueError(f"{i+1} ページで確認欄を検出できません")
            for j, rect in enumerate(boxes, 1):
                field = pdf.Widget()
                field.field_name = f"sheet_{i-1:02}_item_{j:02}"
                field.field_type = pdf.PDF_WIDGET_TYPE_CHECKBOX
                field.rect = rect
                field.field_value = False
                field.text_color = (0.05, 0.24, 0.52)
                page.add_widget(field)
            count += len(boxes)
            line, = (d["rect"] for d in shapes if 105 < d["rect"].width < 111
                     and d["rect"].height < 1 and d["rect"].x0 > 430 and d["rect"].y0 > 500)
            date = pdf.Widget()
            date.field_name = f"sheet_{i-1:02}_date"
            date.field_type = pdf.PDF_WIDGET_TYPE_TEXT
            date.rect = pdf.Rect(line.x0, line.y0 - 16, line.x1, line.y0)
            date.text_maxlen = 10
            date.text_fontsize = 10
            date.field_value = ""
            page.add_widget(date)
        if count != sum(EXPECTED.values()):
            raise ValueError(f"確認欄の数が異なります {count}")
        # 日付欄の書き換え時にも /Helv が見つかるよう、フォーム全体のリソースに登録。
        font = doc[2].insert_font(fontname="helv")
        doc.xref_set_key(doc.pdf_catalog(), "AcroForm/DR", f"<</Font <</Helv {font} 0 R>>>>")
        doc.saveIncr()


if __name__ == "__main__":
    add_fields(Path(__file__).resolve().parents[1] / ".private/docs-PDF/7400sCCP8_checklist.pdf")
