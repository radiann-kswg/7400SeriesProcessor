"""2026-12-20 発行分の訂正表と差し替え用紙を組む。python -m scripts.build_panel_errata"""
import html
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED

import pymupdf as pdf

from . import build_handout as b, gen_card

DATE = '2026-12-20'
OUT = b.ROOT / '.temp/panel-errata-20261220'
BOOKS = b.ROOT / '.private/docs-PDF'
ERRATA = '7400sCCP8_errata'
WIRING = '7400sCCP8_wiring'
STAMP = """
@page { @bottom-right {content:"版 A　訂正　2026-12-20";font:700 8pt "Noto Sans JP",Meiryo,sans-serif;color:#174e99;} }
"""
CSS = """
.pinbox { display:grid; grid-template-columns:47% auto; gap:6mm; height:537pt; margin:2mm 0 5mm; }
.pinbox table { width:100%; font:9pt Consolas,monospace; margin:0; }
.pinbox :is(td,th) { vertical-align:middle; padding:0 5pt; }
.pinbox th { font:700 9pt "Noto Sans JP",sans-serif; height:19pt; color:white; background:#203448; }
.pinbox td:nth-child(odd) { text-align:right; color:#42556a; background:#f0f4f9; width:14%; }
.pinbox tr:nth-child(5n+2) td {border-top:1pt solid #a0b2c4;}
.pinbox td.nc { font-weight:bold; background:#e2edff; color:#134987; }
.pinbox article { font-size:9.5pt; line-height:1.55; }
.pinbox h3 { border-top:1pt solid #526479; padding-top:2mm; margin:4mm 0 1mm; }
.pinbox h3:first-child { margin-top:0; padding:0; border:none; font-size:13pt; }
"""
INDEX = """
.cover, .toc {display:none;}
.chapter {font-size:10pt;}
blockquote {font-size:10.5pt; padding:3mm 4mm; background:#edf4fc;}
blockquote strong {font-size:12pt; color:#16488c;}
h2 {margin-top:6mm;}
table {width:100%; font-size:9.5pt; line-height:1.5;}
colgroup {display:none;}
td, th {vertical-align:middle; padding:2.5mm 2mm;}
th {color:white; background:#203448;}
td:first-child {font-weight:bold;}
tbody tr:nth-child(even) {background:#f4f7fa;}
.chapter:has(#ch0) th:nth-child(2) {width:34mm;}
.chapter:has(#ch0) th:nth-child(3) {width:40mm;}
.chapter:has(#ch1) table {font-size:9pt;}
.chapter:has(#ch1) :is(th,td) {padding:1.85mm 1.7mm;}
.chapter:has(#ch1) :is(td:nth-child(2),td:nth-child(3),td:last-child) {color:#16488c;font-weight:700;}
.chapter:has(#ch0) :is(th,td):first-child {width:11mm;text-align:center;}
p,td {text-wrap:pretty;}
@page { @bottom-center {content:counter(page) " / 18";} }
"""


def pins():
    signals = gen_card.load_card('pmem')['connector']['signals']
    assert len(signals) == 76 and signals[-2:] == ['NC', 'GND']
    def pair(k):
        signal = html.escape(signals[k-1])
        cls = ' class="nc"' if k == 75 else ''
        return f'<td>{k}</td><td{cls}>{signal}</td>'
    rows = ''.join(f'<tr>{pair(i)}{pair(i+38)}</tr>' for i in range(1, 39))
    return f"""<div class="pinbox"><table><thead><tr>{'<th>端子</th><th>信号</th>'*2}</tr></thead>
    <tbody>{rows}</tbody></table><article>
    <h3>表 3-1　接続口 J1 の並び</h3>
    <p>版 A は 76 極。本体 J10 の同じ番号に対応する。左列は 1〜38 番、右列は 39〜76 番。</p>
    <blockquote><strong>75 番　NC（未接続）</strong><br>
    PANEL_OK は版 A では未採用。本体の J10.75 と J12.61 は互いに接続しない。<br>76 番は GND。旧 74 極版と混用しない。</blockquote>
    <h3>アドレス・データ・命令</h3>
    <p><b>PC0〜7</b>　プログラムカウンタからの番地<br>
    <b>LA0〜7</b>　ローダからの番地<br>
    <b>PD0〜15</b>　SRAM の出力とローダの書込データが同じ線を使う。<br>
    <b>IR0〜15</b>　U3・U4 が常に駆動する。</p>
    <h3>制御とリセット</h3>
    <p>23〜25 番は RUN・PWE_n・LOE_n、67・68 番は T0_n・RST_n。70 番の LBUF_n はローダのバッファに許可を返す。</p>
    <p>73 番の RESET_SW は U10 の RESET から D26 を通って clk へ向かう。</p>
    <h3>電源・実装上の確認</h3>
    <p>VCC は 1・72 番。GND は 18 本。1〜74 番の順番は従来どおり。コネクタの形状は未確定。電池線は外に出さない。</p>
    <p>RST_n の L 側の余裕は 4 − 3.803 = 0.197 mA（設計書 5.2 節）。ローダや配線を追加する際は再計算する。</p>
    <p>電流の試算は約 364 mA（同 5.5 節）。動的消費などは別で、電源の上限値には使えない。</p>
    </article></div>"""


def typeset(name, doc, stamp=True):
    def replace(old, new):
        nonlocal doc
        if doc.count(old) != 1:
            raise ValueError(f'{name} の対象が変化したため再確認が必要: {old[:55]}')
        doc = doc.replace(old, new)
    replace('</style>', (INDEX if name == ERRATA else CSS + (STAMP if stamp else '')) + '</style>')
    if name in ('j1_proposal', 'pmem'):
        doc = re.sub(r'<th>基準</th><td>.*?</td>', '<th>基準</th><td><code>3d3dd3f</code></td>', doc, count=1)
    if name == 'j1_proposal':
        replace('3 章は版 A を変えない審査中の別案、付録 A は所有者の目視 DR の下準備で、どちらも採否は未決。',
                '3 章の PANEL_OK は版 A では未採用です。30 本目の信号として追加する案の採否は保留しています。付録 A は所有者の目視 DR に先立つ照合記録です。')
    elif name == 'pmem':
        replace('旧 74 極の清書図は更新待ち。従来の番号を保ち、本体 J10 と同番で許可用の独立 NC と帰路を追加した。PANEL_OK 回路は未実装。電池線は外に出さない。旧版と混用しない。',
                '本体 J10 と同番で、75 番は NC、76 番は GND。PANEL_OK は版 A では未採用。電池線は外に出さない。旧 74 極版と混用しない。')
        replace('PANEL_OK 生成回路の追加まで開放。J12.61 とは接続しない', 'PANEL_OK は版 A では未採用。J12.61 とは接続しない')
        fig = json.loads(b.read_text(b.ROOT / 'docs/handouts/pmem.json'))['chapters'][2]['figure_before']
        replace(b.figure(**fig), pins())
    return doc


def render(name):
    return b.build(name, DATE, OUT, None, True, prepare_print=lambda doc: typeset(name, doc))


def tagged_pmem():
    # 端子表の行・セルを含む文書構造を使う。訂正日は交換する用紙だけから取り込む。
    return b.build('pmem', DATE, OUT / 'tagged', None, False,
                   prepare_print=lambda doc: typeset('pmem', doc, stamp=False))


def mapping():
    """差し替え表を読み、本冊・別冊の両方と照合する。ページはすべて 1 始まり。"""
    conf = json.loads(b.read_text(b.ROOT / f'docs/handouts/{WIRING}.json'))['chapters']
    md = b.read_text(b.ROOT / 'docs/handouts' / ERRATA / 'wiring.md')
    rows = [row.strip('|').split('|') for row in md.splitlines() if re.match(r'^\| [a-z]', row)]
    assert len(rows) == 12
    for expected, row in enumerate(rows, 7):
        card, old, fig, source, title, output = (s.strip() for s in row)
        item = conf[int(fig)-1]
        assert (item['num'], item['title'], item['schematic']) == (fig, title, f'hw/wiring/{card}/svg/{card}.svg')
        assert int(source) == int(fig)+2 and int(output) == expected
        with pdf.open(BOOKS / f'{card}.pdf') as original:
            wide = [i+1 for i, p in enumerate(original) if p.rect.width > p.rect.height]
            assert wide == [int(old)] and f'/{card}.svg' in original[int(old)-1].get_text()
            assert '3d3dd3f' in original[0].get_text()
            yield card, int(old), len(original), fig, int(source), title


def swap(book, number, packet, k):
    # 元ページを参照するしおり・目次リンクを維持して、描画内容だけを移す。
    assert book[number-1].rect == packet[k-1].rect and not book[number-1].get_links()
    book.insert_pdf(packet, from_page=k-1, to_page=k-1, links=False)
    dst, src = book.page_xref(number-1), book.page_xref(len(book)-1)
    for key in ('Contents', 'Resources'):
        book.xref_set_key(dst, key, book.xref_get_key(src, key)[1])
    book.delete_page(len(book)-1)


def package(files):
    packet = pdf.open()
    with pdf.open(files[ERRATA]) as guide:
        assert len(guide) == 2 and '**' not in guide[1].get_text()
        packet.insert_pdf(guide, links=False)
    items = [('j1_proposal', 1), ('pmem', 4), ('pmem', 12), ('pmem', 26)]
    toc = [[1, '訂正表　本文・表紙', 1], [1, '回路図の差し替え表', 2], [1, 'A4　本文・表紙', 3]]
    for name, num in items:
        with pdf.open(files[name]) as src, pdf.open(BOOKS / f'{name}.pdf') as orig:
            assert len(src) == len(orig) == (23 if name == 'j1_proposal' else 36)
            assert '3d3dd3f' in orig[0].get_text() and '未採用' in ''.join(src[num-1].get_text().split())
            packet.insert_pdf(src, from_page=num-1, to_page=num-1, links=False)
            toc.append([2, f'{"J1 割当" if num == 1 else name}　p. {num}', len(packet)])
    toc.append([1, 'A3　配線図集からの差し替え', 7])
    with pdf.open(BOOKS / f'{WIRING}.pdf') as wiring:
        assert len(wiring) == 17 and '44bcbf0' in wiring[0].get_text()
        for card, dest, total, fig, page, title in mapping():
            text = wiring[page-1].get_text()
            assert f'/ {card} /' in text and title in text and f'{page} / 17' in text
            packet.insert_pdf(wiring, from_page=page-1, to_page=page-1, links=False)
            packet[-1].insert_text((28.5, 825), f'{card}    /    p. {dest} of {total}       |       REV A     -     FIG. {fig}',
                                   color=(.09, .30, .57), fontname='hebo', fontsize=10)
            items.append((card, dest))
            toc.append([2, f'{card}　p. {dest}　／　図 {fig}　{title}', len(packet)])
    assert len(set(items)) == 16 and len(set(name for name, _ in items)) == 13
    with ZipFile(OUT / '7400sCCP8_revised.zip', 'w', ZIP_DEFLATED) as archive:
        for name in sorted(set(name for name, _ in items)):
            path = BOOKS / f'{name}.pdf'
            with pdf.open(files['tagged'] if name == 'pmem' else path) as book, pdf.open(path) as original:
                for k, (card, n) in enumerate(items, 3):
                    if card == name:
                        swap(book, n, packet, k)
                # 訂正した端子表の小見出しだけがしおりに加わる。
                volume_toc = book.get_toc()
                if name == 'pmem':
                    volume_toc = [t for t in volume_toc if not (t[0] == 2 and t[2] == 12)]
                assert original.get_toc() == volume_toc and len(book) == len(original)
                if name == 'pmem':
                    for n in range(1, len(book)+1):
                        if (name, n) in items:
                            continue
                        page, prior = book[n-1], original[n-1]
                        assert page.get_text() == prior.get_text(), (name, n)
                        # 26 頁の文言で前頁の表の幅も変わる。対象外の用紙は元の版を維持する。
                        if page.get_pixmap().digest != prior.get_pixmap().digest:
                            swap(book, n, original, n)
                book.set_metadata(dict(book.metadata, title=book.metadata['title'] + '（版 A 差し替え済み）'))
                archive.writestr(f'{name}.pdf', book.tobytes(garbage=3, deflate=True))
    packet.set_metadata({'title':'7400sCCP8　訂正表・回路図差し替え表と差し替え用紙（版 A）'})
    assert len(toc) == 20 and toc[-1][2] == len(packet) == 18
    packet.set_toc(toc)
    for idx, numbers in enumerate((range(3,7), range(7,19))):
        table = packet[idx]
        for k in numbers:
            y, = [(y0+y1)/2 for x,y0,_,y1,w,*_ in table.get_text('words')
                  if w == str(k) and (x > 510 if idx else x < 85)]
            area = pdf.Rect(45, y-11, 550, y+11)
            table.insert_link({'kind':pdf.LINK_GOTO, 'from':area, 'page':k-1})
            sheet = packet[k-1]
            footer = pdf.Rect(0, 803, sheet.rect.width, 840)
            sheet.insert_link({'kind':pdf.LINK_GOTO, 'from':footer, 'page':idx})
    packet.save(OUT / f'{ERRATA}.pdf', garbage=3, deflate=True)
    packet.close()


if __name__ == '__main__':
    package({'tagged': tagged_pmem(), **{name: render(name) for name in (ERRATA, 'j1_proposal', 'pmem')}})
