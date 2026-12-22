"""Codex の設計案（D146、cutoff.py）の結線を、IC の足の番号つきの JSON にする。

使い方: python -B netlist.py <2026-12-22_order の場所>
設計案のファイルはまだ push されていないので、場所を引数で渡す。読むだけで変えない。
足の割り当てが決まっていない部分には仮の IC（X1・X2・W1〜W3）を当て、結線が cutoff.py と同じことを確かめる。
"""
import hashlib
import json
import sys
from pathlib import Path

ORDER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ORDER))
import cutoff
import pulse

parts = {c["ref"]: dict(ref=c["ref"], part=c["part"], pins=dict(c["pins"])) for c in pulse.build()["components"] if "part" in c}
for ref, pin, old, new in [("U2", "1", "SAFE", "LIVE"), ("U4", "11", "LOG", "LOG_OK"), ("U6", "12", "GND", "PULSE"), ("U6", "11", "NC", "DRIVE")]:
    assert parts[ref]["pins"][pin] == old
    parts[ref]["pins"][pin] = new
for c in cutoff.paths():
    parts[c["ref"]] = dict(ref=c["ref"], part=c["part"], pins=dict(c["pins"]))
for ref, part, wires in [
    ("X1", "74x11", "SAFE ON_TIME LOG ON_TIME RC_OK LOG_OK GND LONG S2 S3 S4 LIVE RC_OK VCC"),
    ("X2", "74x32", "LONG LATE FAIL_D GND GND NC GND NC GND GND NC GND GND VCC"),
    ("W1", "74x74", "VCC PULSE WATCH VCC S1 NC GND NC S2 VCC WATCH S1 VCC VCC"),
    ("W2", "74x74", "VCC S2 WATCH VCC S3 NC GND NC S4 VCC WATCH S3 VCC VCC"),
    ("W3", "74x74", "VCC FAIL_D WATCH VCC LATE ON_TIME GND NC RC_OK VCC PREARM VCC READY VCC")]:
    parts[ref] = dict(ref=ref, part=part, pins={str(i): n for i, n in enumerate(wires.split(), 1)})
# 監視の段の組み替え。RC_OK と LATE を別の IC にする（W1 と W3 の後半を入れ替える）
split = {r: dict(p, pins=dict(p["pins"])) for r, p in parts.items()}
for i in range(8, 14):
    split["W1"]["pins"][str(i)], split["W3"]["pins"][str(i)] = parts["W3"]["pins"][str(i)], parts["W1"]["pins"][str(i)]


def shape(gates, ffs):
    kind = {all: "and", any: "or"}
    # 片方が VCC の入力と、使わない出力は比べない
    return (sorted((kind.get(f, "nand"), sorted(n for n in p if n != "VCC"), y) for f, p, y in gates if y != "NC"),
            sorted(map(str, ffs)))


theirs = cutoff.Cutoff().g
for p in (parts, split):
    ours = pulse.Gate(dict(components=list(p.values())))
    a, b = shape(ours.gates, ours.ffs), shape(theirs.gates, theirs.ffs)
    assert a == b, [set(map(str, x)) ^ set(map(str, y)) for x, y in zip(a, b)]
files = {n: hashlib.sha256((ORDER / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12] for n in ("pulse.py", "deadline.py", "rc_guard.py", "cutoff.py")}
print(json.dumps(dict(parts=list(parts.values()), split=list(split.values()), files=files)))
