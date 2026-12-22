"""製造用 ZIP から、A4 に原寸で印刷する紙型と確認表（HTML）を作る。HTML はヘッドレス Chrome で PDF にする。

使い方: python paper.py <出力.html> <ZIP のフォルダ> <gerber_view.py の出力先>
必要なもの: gerbonara
"""
import glob, hashlib, html, math, os, re, sys, zipfile

from gerbonara import GerberFile, MM

from gerber_view import drill, outline

out, zips, img = sys.argv[1:4]
CARDS = {   # 名前: (版, 載せて確かめる部品)
    "rsel": ("P4", "DIP-16 ×2、DIP-20 ×2、2×20 ヘッダ、SIP-9 ×3、LED ×8、0.1 µF ×4、47 µF"),
    "alu8": ("P3", "DIP-24（600 mil）×2、DIP-16、2×20 ヘッダ、抵抗 1 本、0.1 µF ×3、47 µF"),
    "bsel": ("P3", "DIP-16 ×2、DIP-20、2×18 ヘッダ、SIP-9、LED ×8、0.1 µF ×3、47 µF"),
    "acc": ("P4", "DIP-20 ×2、2×11 ヘッダ、SIP-9、LED ×8、0.1 µF ×2、47 µF"),
    "ram": ("P3", "DIP-16 ×2、DIP-20、2×14 ヘッダ、SIP-9、0.1 µF ×3、47 µF"),
    "mul": ("P4", "DIP-16 ×2、2×12 ヘッダ、SIP-9、0.1 µF ×2、47 µF"),
    "io": ("P2", "60 極の箱形ヘッダ ×2、2×10 ソケット、8 極と 1 極の DIP スイッチ、支柱 8 本"),
    "reg8_574": ("P2", "DIP-20、2×10 ヘッダ、0.1 µF（io の J3 に重ねる）"),
}


def plate(name, x, y):
    rev, parts = CARDS[name]
    z, = glob.glob(f"{zips}/7400sCCP8_{name}_{rev}_*_gerber.zip")
    zf = zipfile.ZipFile(z); f = {re.sub(r"^.*?-", "", n).rsplit(".", 1)[0]: zf.read(n).decode() for n in zf.namelist()}
    x0, y0, x1, y1 = outline(f["Edge_Cuts"]); w, h = round(x1 - x0, 3), round(y1 - y0, 3)
    silk = str(GerberFile.from_string(f["F_Silkscreen"]).to_svg(force_bounds=((x0, y0), (x1, y1)), arg_unit=MM, svg_unit=MM, fg="#8f8f8f", bg="none"))
    vb = re.search(r'viewBox="([^"]+)"', silk)[1]; body = silk[silk.index(">", silk.index("<svg")) + 1:silk.rindex("</svg>")]
    s = [f'<text x="{x}" y="{y - 6}" class="n">{name}<tspan class="v" dx="1.6">{rev}　{w:g} × {h:g} mm</tspan></text>',
         f'<text x="{x}" y="{y - 2}" class="p">{html.escape(parts)}</text>',
         f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="{vb}">{body}</svg>',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" class="e"/>']
    for d, hx, hy, plated in drill(f["PTH"]) + drill(f["NPTH"]):
        if d < 0.5: continue                                   # ビアは描かない
        cx, cy = round(x + hx - x0, 3), round(y + y1 - hy, 3)
        s.append(f'<circle cx="{cx}" cy="{cy}" r="{d / 2 + (0.06 if plated else 0.1)}" class="{"h" if plated else "m"}"/>')      # 線の内側の縁が仕上がり穴の径
        if not plated:
            s.append(f'<circle cx="{cx}" cy="{cy}" r="4.075" class="k"/><path d="M{cx - 2.6} {cy}h5.2M{cx} {cy - 2.6}v5.2" class="c"/>')
    return "".join(s), h


def ruler(x, y):
    t = "".join(f'<path d="M{x + i} {y}v{3 if i % 10 == 0 else 2 if i % 5 == 0 else 1.2}" class="r"/>' for i in range(101))
    t += "".join(f'<text x="{x + i}" y="{y + 6}" class="t" text-anchor="middle">{i}</text>' for i in range(0, 101, 20))
    t += "".join(f'<path d="M{x + 180} {y - 5 + i}h-{3 if i % 10 == 0 else 2 if i % 5 == 0 else 1.2}" class="r"/>' for i in range(21))
    t += f'<text x="{x + 175}" y="{y + 6}" class="t" text-anchor="end">縦も測って 20 mm</text>'
    return t + f'<path d="M{x} {y}h100M{x + 180} {y - 5}v20" class="r"/>'


def page(title, note, plates):
    b = f'<text x="12" y="15" class="h1">{title}</text><text x="12" y="20.4" class="p">{note}</text>{ruler(12, 27)}'
    for name, x, y in plates: b += plate(name, x, y)[0]
    return f'<svg class="sheet" width="210mm" height="297mm" viewBox="0 0 210 297">{b}</svg>'


NOTE = {"rsel": "「R4」の 4 にビアの穴が掛かる。v1.00 で離す", "bsel": "「B5」にビアの穴が掛かる。次の版で離す。型番は P4 で変わる", "mul": "部品番号「C2」にビアの穴が掛かる。v1.00 で離す", "io": "発注は保留中"}


def views(names):
    b = ""
    for n in names:
        t = f"{n}_{CARDS[n][0]}"; u = [f'file://{os.path.abspath(img)}/{t}_{s}.png' for s in ("top", "bottom")]
        b += (f'<h2>{n}　{CARDS[n][0]}</h2><p>{NOTE.get(n, "気づいた点なし")}</p><div class="g"><figure><img src="{u[0]}"><figcaption>表</figcaption></figure>'
              f'<figure><img src="{u[1]}"><figcaption>裏（裏から見た向き）</figcaption></figure></div>')
    return f"<section>{b}</section>"


rows = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "checklist.html"), encoding="utf-8").read()
note = "倍率 100 %（「用紙に合わせる」を切る）で印刷し、下の目盛りを定規で測って 100 mm なら使える。　丸 = 仕上がり穴、点線 = 支柱の座が収まる直径 8.0 mm"
doc = f"""<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>7400sCCP8 先行 8 枚の発注前の確認</title><style>
@page{{size:A4;margin:0}}*{{box-sizing:border-box}}body{{margin:0;font-family:"IPAPGothic",sans-serif;color:#141414}}
.sheet{{display:block;break-after:page;break-inside:avoid}}.sheet:last-child{{break-after:auto}}
svg.sheet text{{font-family:"IPAPGothic",sans-serif}}.h1{{font-size:5px;font-weight:700}}.n{{font-size:4.2px;font-weight:700}}.v{{font-size:3px;font-weight:400}}.p{{font-size:2.65px;fill:#333}}.t{{font-size:2.6px}}
.e{{fill:none;stroke:#000;stroke-width:.2}}.h{{fill:#fff;stroke:#000;stroke-width:.12}}.m{{fill:#fff;stroke:#000;stroke-width:.2}}.k{{fill:none;stroke:#000;stroke-width:.15;stroke-dasharray:.8 .6}}.c,.r{{fill:none;stroke:#000;stroke-width:.12}}
section{{width:210mm;height:297mm;padding:13mm 14mm;font-size:9.2pt;line-height:1.5}}h1{{font-size:15pt;margin:0 0 1.5mm}}h2{{font-size:11pt;margin:5mm 0 1.2mm;border-bottom:.35mm solid #141414;padding-bottom:.6mm}}
p{{margin:0 0 1.5mm}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:.15mm solid #999;padding:1.05mm 1.5mm;vertical-align:top;text-align:left}}th{{font-size:8.2pt;color:#444;font-weight:400}}
td.b{{width:6mm;padding-left:0}}td.b::before{{content:"";display:block;width:3.6mm;height:3.6mm;border:.3mm solid #141414;margin-top:.6mm}}td.w{{width:43mm;font-weight:700}}td.c{{width:40mm}}
section{{break-after:page}}.g{{display:flex;gap:4mm;align-items:flex-start}}figure{{margin:0;flex:1}}figure img{{width:100%;display:block}}figcaption{{font-size:8pt;margin-top:.8mm}}
</style><body>{rows}
{views(["acc", "alu8", "ram"])}{views(["rsel", "mul", "reg8_574"])}{views(["bsel", "io"])}
{page("実寸の紙型 1　本体に挿す 6 枚", note, [("rsel", 12, 50), ("alu8", 115, 50), ("bsel", 12, 134), ("acc", 115, 134), ("ram", 12, 202), ("mul", 115, 202)])}
{page("実寸の紙型 2　io（発注は保留中）と reg8_574", note, [("io", 12, 50), ("reg8_574", 125, 50)])}
</body></html>"""
open(out, "w", encoding="utf-8").write(doc)
