"""2026-12-20 の訂正済み 13 冊と別冊から、記入欄を含む本冊 15 冊を組む。"""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import pymupdf as pdf

from .build_panel_errata import mapping

INK = (0.11, 0.19, 0.28)
BLUE = (0.09, 0.31, 0.60)
LIGHT = (0.93, 0.96, 0.99)
J1 = 'j1_proposal'
PORTS = {11: '本体のカード間配線', 14: 'ローダの接続口', 15: '操作部の接続口'}


def go(page, rect, target):
    page.insert_link({'kind': pdf.LINK_GOTO, 'from': pdf.Rect(rect), 'page': target})


def label(page, x, y, text, size=10, color=INK, bold=False):
    face = 'meiryob.ttc' if bold else 'meiryo.ttc'
    page.insert_text((x, y), text, fontsize=size, color=color, fontname='JpB' if bold else 'JpR',
                     fontfile='C:/Windows/Fonts/' + face)


def guide(doc, layer, name, pairs):
    """表紙の余白と既存の目次の末尾に、この分冊内だけで使える案内を加える。"""
    cover = layer.new_page(width=595.44, height=841.92)
    label(cover, 45, 53, '版 A　統合版', 10, BLUE, True)
    label(cover, 386, 53, '配線図と確認票を開く　　目次へ ›', 9, BLUE, True)
    go(doc[0], (380, 36, 551, 64), 1)
    menu = layer.new_page(width=595.44, height=841.92)
    top = max(b[3] for b in doc[1].get_text('blocks') if b[1] < 790) + 35
    bottom = top + 104 + 30 * len(pairs)
    assert bottom < 788
    menu.draw_rect((45, top, 550, bottom), fill=LIGHT, color=None)
    menu.draw_rect((45, top, 48, bottom), fill=BLUE, color=None)
    label(menu, 60, top+22, '配線図と確認票', 12, INK, True)
    hint = '本体と接続口' if name == J1 else 'カード内の配線'
    label(menu, 165, top+22, hint, 9)
    for i, (fig, title, pos) in enumerate(pairs):
        y = top + 48 + 30*i
        label(menu, 60, y, f'図 {fig:02}', 10, BLUE, True)
        label(menu, 105, y, title, 10, INK, True)
        for j, caption in enumerate(('配線図', '確認票')):
            x = 352 + 93*j
            menu.draw_rect((x, y-15, x+87, y+6), color=BLUE, fill=(1,1,1), width=.6)
            label(menu, x+9, y, f'{caption}　p. {pos+j+1}', 9, BLUE, True)
            go(doc[1], (x, y-15, x+87, y+6), pos+j)
    label(menu, 60, bottom-49, '線の途中の点は接続、点のない交差は通過、× は未接続です。IC は上面から見ます。', 9)
    label(menu, 60, bottom-33, '資料で照合した項目と、実測して確かめた項目に印を付けます。保留の理由は記録欄に残します。', 9)
    note = 'カード間の接続は「J1 割当」の図 11 を参照してください。記入後は別名で保存してください。'
    if name in (J1, 'pmem'):
        note = '版 A では許可線を採用していません。本体の J10.75 と J12.61 は独立した未接続端子です。'
    label(menu, 60, bottom-17, note, 9)
    for fig, _, pos in pairs:
        drawing = layer.new_page(width=doc[pos].rect.width, height=doc[pos].rect.height)
        label(drawing, 29, 825, f'図 {fig:02}　　確認票へ　p. {pos+2}', 10, BLUE, True)
        label(drawing, 1100, 825, '目次に戻る', 9, BLUE, True)
        go(doc[pos], (23, 806, 184, 837), pos+1)
        go(doc[pos], (1090, 806, 1164, 837), 1)
        form = layer.new_page(width=595.44, height=841.92)
        label(form, 410, 64, f'図 {fig:02}　配線図に戻る　p. {pos+1}', 9, BLUE, True)
        go(doc[pos+1], (404, 47, 550, 72), pos)
        go(doc[pos+1], (502, 733, 554, 758), 1)


def assemble(doc, name, pairs, wiring, checklist):
    # pos は統合後の図の 0 始まりの頁。元の目次の参照は元頁のオブジェクトを保つ。
    for fig, title, pos in pairs:
        idx = fig+1
        assert title in wiring[idx].get_text() and title in checklist[idx].get_text()
        if name == J1:
            doc.insert_pdf(wiring, from_page=idx, to_page=idx, start_at=pos, links=False)
        else:
            assert title in doc[pos].get_text() and doc[pos].rect == wiring[idx].rect
        doc.insert_pdf(checklist, from_page=idx, to_page=idx, start_at=pos+1, links=False, widgets=True)
    toc = doc.get_toc(simple=False)
    for fig, title, pos in pairs:
        if name == J1:
            toc.append([1, f'図 {fig:02}　{title}', pos+1])
        else:
            item, = [t for t in toc if t[1] == '回路図' and t[2] == pos+1]
            item[1] = f'回路図　図 {fig:02}　{title}'
        toc.append([2, f'確認票　図 {fig:02}　{title}', pos+2])
    doc.set_toc(sorted(toc, key=lambda t:t[2]), collapse=0)
    diagrams = {p for _, _, p in pairs}
    for i in range(len(doc)):
        page = doc[i]
        x = page.rect.width/2
        # 元の版のノンブルと、差し替え用紙の左下の旧頁だけを外す。
        page.add_redact_annot((0 if i in diagrams else x-28, 806, x+28, 834), fill=False)
        if i-1 in diagrams:
            page.add_redact_annot((250, 50, 553, 69), fill=False)
        page.apply_redactions(images=0, graphics=0)
        if i-1 in diagrams:
            # 旧参照の全角空白は、消去後に位置のない読み上げ用テキストだけが残る。
            empty = b'/Span<</ActualText<FEFF3000>>>BDC EMC'
            for xref in page.get_contents():
                stream = doc.xref_stream(xref)
                if empty in stream:
                    doc.update_stream(xref, stream.replace(empty, b''))
        number = f'{i+1} / {len(doc)}'
        page.insert_text((x-pdf.get_text_length(number,fontsize=8)/2, 825 if i in diagrams else 819),
                         number, fontsize=8, color=INK)
    with pdf.open() as layer:
        guide(doc, layer, name, pairs)
        layer.subset_fonts()
        pages = [0, 1] + [k for _, _, p in pairs for k in (p, p+1)]
        for j, i in enumerate(pages):
            page = doc[i]
            page.show_pdf_page(page.rect, layer, j)
    doc.set_metadata(dict(doc.metadata, title=doc.metadata['title'].split('（版 A 差し替え')[0]+'（版 A 統合版）'))
    return doc.tobytes(garbage=3, deflate=True)


def build(folder, source, output):
    date = '2026-12-20'
    def file(key, group='別冊'):
        return folder / group / f'7400sCCP8_{key}_{date}.pdf'
    plan = {card: [(int(fig), title, dest-1)] for card, dest, _, fig, _, title in mapping()}
    plan[J1] = [(fig, title, 13+2*i) for i, (fig, title) in enumerate(PORTS.items())]
    assert sorted(fig for entries in plan.values() for fig, _, _ in entries) == list(range(1,16))
    with ZipFile(source) as old, pdf.open(file('wiring')) as wiring, pdf.open(file('checklist')) as checklist:
        assert set(old.namelist()) == {k+'.pdf' for k in plan} and checklist.is_form_pdf == 113
        with ZipFile(output, 'x', ZIP_DEFLATED) as new:
            for key in ('design', 'owner_checklist'):
                new.write(file(key, '本冊'), key+'.pdf')
            for key, pairs in plan.items():
                with pdf.open(stream=old.read(key+'.pdf'), filetype='pdf') as doc, pdf.open(file(key, '本冊')) as original:
                    assert len(doc) == len(original) and '3d3dd3f' in doc[0].get_text()
                    for number in {J1: [1], 'pmem': [4, 12, 26]}.get(key, []):
                        assert '未採用' in ''.join(doc[number-1].get_text().split())
                    data = assemble(doc, key, pairs, wiring, checklist)
                    assert doc.is_form_pdf == sum(len(list(checklist[f+1].widgets())) for f, _, _ in pairs)
                    new.writestr(key+'.pdf', data)
                    print(key, len(doc), doc.is_form_pdf, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='本冊と別冊のフォルダを置いた場所')
    parser.add_argument('source', type=Path, help='訂正済み 13 冊の ZIP')
    parser.add_argument('output', type=Path, help='新規出力の ZIP')
    args = parser.parse_args()
    build(args.folder, args.source, args.output)
