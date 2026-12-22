"""囲いの説明図 shell.png と、符号の表 shell_codes.csv。"""
import csv, json, os
from PIL import Image, ImageDraw, ImageFont
from shell_geom import *
FP = next(p for p in ["/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf", r"C:\Windows\Fonts\meiryo.ttc"] if os.path.exists(p))
f = lambda s: ImageFont.truetype(FP, s)
code = {tuple(k.split(":")): tuple(v) for k, v in json.load(open("code.json")).items()}
W, H = 2000, 2130
im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
RING, SK, SOC, PIN, BRD = "#cfe3d4", "#f3c98b", "#4b5563", "#b45309", "#1f6f3b"
def T(x, y, s, z=24, c="#222"): d.text((x, y), s, font=f(z), fill=c)
T(50, 26, "逆挿し・差し違え止めの「囲い」（案、D88・D102）", 40, "black")
T(50, 82, "母板の輪とカードの筒を、手前の支柱 H1・H2 で共締めする。カードの基板は作業版 P3・P4 のまま変えない", 24, "#444")
# ---- 平面図
def plan(ox, oy, S, c, show):
    LL = L(c); X = lambda x: ox + x*S; Y = lambda y: oy + y*S
    R = lambda x0, y0, x1, y1, **k: d.rectangle([X(min(x0,x1)), Y(min(y0,y1)), X(max(x0,x1)), Y(max(y0,y1))], **k)
    if show in ("ring", "both"):
        R(-EX_L, RO[1], LL+EX_R, RO[0], fill=RING, outline="#1f6f3b", width=3)
        R(-RI[0], RI[2], LL+RI[0], RI[1], fill="white", outline="#1f6f3b", width=2)
        R(-SOCK[0], SOCK[2], LL+SOCK[0], SOCK[1], fill="#9ca3af", outline="#111", width=2)
    if show == "skirt":
        R(-EX_L, HY-3.2, LL+EX_R, HY+3.2, fill="#fbeedb", outline="#92400e", width=1)
    if show in ("skirt", "both"):
        R(-SO[0], SO[2], LL+SO[0], SO[1], fill=SK, outline="#92400e", width=3)
        R(-SI[0], SI[2], LL+SI[0], SI[1], fill="white" if show == "skirt" else "#9ca3af", outline="#92400e", width=2)
        for x, s in ribs(c, code):
            y0, y1 = (SI[1], SO[1]) if s == "F" else (SO[2], SI[2])
            R(x-SLOT_W/2, y0, x+SLOT_W/2, y1, fill="white")
    if show in ("ring", "both"):
        for x, s in ribs(c, code):
            y0, y1 = (SI[1]+.2, RI[1]+.3) if s == "F" else (RI[2]-.3, SI[2]-.2)
            R(x-RIB_W/2, y0, x+RIB_W/2, y1, fill="#1f6f3b")
    for i in range(N[c]//2):
        for y in (0, -2.54):
            r = .5; d.ellipse([X(2.54*i-r), Y(y-r), X(2.54*i+r), Y(y+r)], fill=PIN if show != "ring" else "#111")
    for hx in (H1X, LL+H2X):
        r = 2.7; d.ellipse([X(hx-r), Y(HY-r), X(hx+r), Y(HY+r)], fill="white", outline="#111", width=3)
        T(X(hx)-20, Y(HY)-14, "H1" if hx < 0 else "H2", 24)
S = 15; ox = 50 + 13.6*S + 10
T(50, 130, "1. 上から見た形（acc 22 極）", 30, "black")
plan(ox, 330, S, "acc", "ring"); T(ox+36*S+20, 200, "母板の輪", 28, "#1f6f3b"); T(ox+36*S+20, 238, "高さ 8.5 mm。ソケットを囲む。", 22); T(ox+36*S+20, 268, "濃い緑 = 突起（カードごとに位置が違う）", 22)
plan(ox, 560, S, "acc", "skirt"); T(ox+36*S+20, 440, "カードの筒", 28, "#92400e"); T(ox+36*S+20, 478, "カードの下面から 10.5 mm。ピンの先より", 22); T(ox+36*S+20, 508, "2.1 mm 長い。切り欠き = 突起の通り道。", 22); T(ox+36*S+20, 538, "薄い所 = 支柱で締める厚さ 1 mm の座", 22)
plan(ox, 790, S, "acc", "both"); T(ox+36*S+20, 670, "かみ合わせ", 28, "black"); T(ox+36*S+20, 708, "すき間 0.5 mm、壁 1.2 mm", 22)
# ---- 断面
def sec(ox, oy, S, h, cap, wrong=False):
    X = lambda y: ox + (y+9)*S; Z = lambda z: oy - z*S
    R = lambda y0, z0, y1, z1, **k: d.rectangle([X(min(y0,y1)), Z(max(z0,z1)), X(max(y0,y1)), Z(min(z0,z1))], **k)
    R(-9, -1.6, 7, 0, fill="#dcebdf", outline=BRD, width=2)
    R(SOCK[2], 0, SOCK[1], SOCK_H, fill="#9ca3af", outline="#111", width=2)
    for y in (0, -2.54): R(y-.4, 1.5, y+.4, SOCK_H, fill="white")
    for a, b in ((RI[1], RO[0]), (RO[1], RI[2])): R(a, 0, b, RING_H, fill=RING, outline="#1f6f3b", width=2)
    R(-9, h, 3.5, h+1.6, fill="#dcebdf", outline=BRD, width=2)
    R(SOCK[2], h-2.54, SOCK[1], h, fill="#374151")
    for y in (0, -2.54): R(y-.32, h-PIN_OUT, y+.32, h+2.6, fill=PIN)
    s = 0
    for a, b in ((SI[1]+s, SO[1]+s), (SO[2]+s, SI[2]+s)): R(a, h-SKIRT, b, h, fill=SK, outline="#92400e", width=2)
    if wrong:
        R(SI[1]+.2, 0, RI[1]+.2, RING_H, fill="#b91c1c")
    T(X(-9), oy+34, cap[0], 24, "black"); T(X(-9), oy+66, cap[1], 21, "#444")
T(50, 930, "2. 横から見た断面（左が奥、右が手前）", 30, "black")
sec(60, 1370, 15, 24, ("降ろす前", "筒が先にソケットを囲む"))
sec(380, 1370, 15, 19.0, ("板の間隔 19.0 mm", "筒の縁が輪とソケットの高さに届く"))
sec(700, 1370, 15, 16.89, ("16.9 mm でピンが入口へ", "ここまでに 2.1 mm の先行"))
sec(1020, 1370, 15, CARD_GAP, ("11 mm で固定", "筒の下は母板まで 0.5 mm"))
sec(1340, 1370, 15, 19.0, ("違うカード（赤 = 突起）", "19.0 mm で止まり、ピンは"), True)
T(1340, 1370+92, "入口まで 2.1 mm 残る", 21, "#444")
# ---- 結果
y = 1510
T(50, y, "3. 計算の結果（11 種 × 11 スロットの 121 通り、回転は 2° 刻みと 0°・180° の近くを 1° 刻み、前後左右 ±0.5 mm）", 30, "black")
for i, s in enumerate(("水平に降ろす限り、違うカード・逆向き・列ずれは全部止まる。極数か向きが合わなければ、閉じた輪と筒の縁がぶつかって入らない。",
        "極数が同じで残る 27 通り（自分の逆向き 11、別カードの正向き 8・逆向き 8）は、突起が止める。",
        "片側から傾けて入れた場合も、間違ったカードのピンが接点に届くには約 13° の傾きが要る（ピン先から支えの端まで最長 9.1 mm、先行 2.11 mm）。",
        "先行が印刷や部品のばらつきで 1.5 mm まで減ると約 9°、1.0 mm なら約 6° になる。突起が無いと 5° 未満で届いてしまう。",
        "公称寸法での計算で、たわみとピンの曲がりは入れていない。1 組を印刷して実物で確かめる。大きな傾きは D102 の手順（電源を外して水平に）で防ぐ。")):
    T(70, y+50+i*36, "・" + s, 22)
y = 1766
T(50, y, "4. 突起の位置（端から数えた列 1〜4。手 = 手前の壁、奥 = 奥の壁）", 30, "black")
rows = []
for i, c in enumerate(N):
    a = {"L": [], "R": []}
    for e in "LR":
        for k in code[(c, e)]:
            front = (k < M) == (e == "L"); a[e].append(("手" if front else "奥") + str(k % M + 1))
    rows.append((c, N[c], "・".join(sorted(a["L"])), "・".join(sorted(a["R"]))))
    xx, yy = 70 + (i//4)*620, y + 52 + (i % 4)*40
    T(xx, yy, f"{c}（{N[c]} 極）", 23); T(xx+230, yy, f"左 {rows[-1][2]}", 23); T(xx+400, yy, f"右 {rows[-1][3]}", 23)
T(50, y+240, "寸法はカタログの公称値から（ピンの出 8.38、ソケット高さ 8.51、板の間隔 11.05 mm）。支柱は H1・H2 が 9 mm、輪と筒の座 1 mm ずつを足して 11 mm。", 22, "#444")
T(50, y+274, "母板は次の版で H1・H2 の位置を作業版 P3・P4 に戻す。io の J3 の輪だけは、C4 を避けて奥の壁を 7.6 mm 欠く。", 22, "#444")
im = im.crop((0, 0, W, y+330)); im.save("shell.png", optimize=True)
with open("shell_codes.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh); w.writerow(["card", "pins", "左端の突起", "右端の突起"]); w.writerows(rows)
print(im.size); [print(r) for r in rows]
