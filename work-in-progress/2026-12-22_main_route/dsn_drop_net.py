# DSN から指定のネット（既定 GND）を除く: 自動配線させず、後で面（ゾーン）でつなぐため
import sys, re
src, dst = sys.argv[1], sys.argv[2]
net = sys.argv[3] if len(sys.argv) > 3 else "GND"
s = open(src, encoding="utf-8").read()
i = s.index("(network")
k = s.index(f"(net {net}\n", i) if f"(net {net}\n" in s[i:] else s.index(f"(net {net} ", i)
depth = 0; j = k
while True:
    if s[j] == "(": depth += 1
    elif s[j] == ")":
        depth -= 1
        if depth == 0: break
    j += 1
# 行ごと消す
ls = s.rfind("\n", 0, k) + 1
le = s.index("\n", j) + 1
s = s[:ls] + s[le:]
s2 = re.sub(r"(\(class [^\n]*?) " + re.escape(net) + r"(\b)", r"\1", s)
open(dst, "w", encoding="utf-8").write(s2)
print("removed", net, "chars", le - ls, "class edits", s2 != s)
