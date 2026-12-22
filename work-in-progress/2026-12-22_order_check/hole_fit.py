"""支柱の穴（NPTH）の径を製造用 ZIP から読み、M3 のねじが通るかと、2 枚の板の穴の位置のずれを吸えるかを計算する。

python hole_fit.py <ZIP>...
"""
import re, sys, zipfile
from collections import Counter
from gerber_view import drill

TOL, POS = 0.08, 0.075        # 穴径の公差（小さい側）と穴の位置の公差。JLCPCB の公開値（README に出典）
SCREW = 3.0                   # M3 の外径の呼び。実際のねじはこれより細い

for z in sys.argv[1:]:
    f = zipfile.ZipFile(z)
    holes = [h for n in f.namelist() if n.endswith(".drl") for h in drill(f.read(n).decode())]
    print(re.sub(r"^.*/", "", z), " めっき無し", dict(Counter(d for d, *_, p in holes if not p)), " めっき", dict(sorted(Counter(d for d, *_, p in holes if p).items())))
print("\n穴の指定  仕上がり最小  1 か所の余り（直径）  2 枚の板で吸えるずれ（片側）  要るずれ（片側、最悪）")
for d in (3.2, 3.3, 3.4, 3.5):
    lo = d - TOL; one = (lo - SCREW) / 2
    # 支柱は上下のねじで留まる。上の板と下の板のそれぞれで、ねじが穴の中を one だけ動ける
    print(f"{d:.1f} mm    {lo:.2f} mm       {lo - SCREW:.2f} mm              ±{2 * one:.2f} mm                    ±{2 * POS:.2f} mm  {'足りる' if 2 * one >= 2 * POS else '足りない'}")
