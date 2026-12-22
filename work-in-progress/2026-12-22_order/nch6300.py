"""D123〜125 の適合性検算。高圧の通電・製造は保留。"""
import json
from math import log

import boost
import digit_review

MIN12, MAX12 = 12*.981, 12*1.019
HIGH = 178*1.03
CLAMP_MIN = 190*(1-.00108*25)
CLAMP_HOT = 210*(1+.00108*115)
DISCHARGE_UF = 60e6/(2*470000*1.05*log(CLAMP_HOT/60))


def enabled(shdn):
    # 端子表の論理。しきい値、制御経路や立下り時間は未定。
    return shdn == 1


def within(low, high, peak=MAX12):
    return low <= MIN12 and max(MAX12,peak) <= high


def models(efficiency=.75):
    c = json.loads(boost.ISO.read_bytes())
    boost.check_boundary(c)
    parts = {x["ref"]:x for x in c["components"]}
    for n in range(1,5):
        assert parts[f"R{n}"]["value"]=="470k"
    for ref,val in {"R19":"10k","R45":"4.7k","R53":"130","D1":"P6KE200A"}.items():
        assert parts[ref]["value"]==val
    # 旧見積の二次側5V分に R45〜48 の公差も入れる。U16 自身の消費等は未算入。
    logic = .025+.012+4*5.25/(4700*.95)+(5.25-1-1.9)/(130*.95)
    result = []
    for led, t, anode, u in ((200,.05,15000,.05),(226,.01,22000,.01)):
        digit = digit_review.current(led,t,anode,u)
        # 1 桁を連続負荷と仮定。小数点単独は電流分流を無視したストレス比較。
        branch = digit["need"]/1000 + HIGH/(470000*.95)
        module = HIGH*branch/efficiency
        result.append(dict(W=module+MAX12*logic, mA=1000*module/MIN12, logic_A=logic,
                           mean=digit["nominal"]*7/64, required_ctr=digit["ratio"],
                           dp=1000*(HIGH-135)/(anode*(1-u)+10000*.95)))
    return result


if __name__ == "__main__":
    print("PS1",MIN12,MAX12,"D1",CLAMP_MIN,CLAMP_HOT,"C",DISCHARGE_UF)
    print(*models(),sep="\n")
    print("HOLD: SHDN, module identity, transient, insulation and tube limits unresolved")
