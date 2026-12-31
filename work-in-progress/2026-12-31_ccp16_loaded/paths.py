"""Compare loaded SHF/MUL endpoints. No delay extrapolation from datasheet CL."""
from math import ceil, log

# Total length mm, pF/mm, pF/pin, aggregate connectors etc. pF, effective ohms
fixtures = {"short": (150,.10,3,4,100), "middle": (350,.15,5,10,330),
            "long": (850,.20,8,20,680), "300p": (0,0,0,300,680)}
loads = {"Q":6, "K":2, "R":12, "WG":4, "WA":8, "ctl":2}


def edges(pf, resistance):
    tau = pf * resistance * .001  # ns
    # Low=0.5, high=2.4. Earliest departure from valid, latest entry into valid.
    return tuple(tau*log(1.9/span) for span in (1.6, 1.5, .4, .3))


def screen(fixture):
    mm, per_mm, pin, fixed, r = fixture
    caps = {n: fixed+mm*per_mm+pins*pin for n,pins in loads.items()}
    late = {n: ceil(max(edges(c,r))) for n,c in caps.items()}
    q,k,b,g,a,s = (late[n] for n in ("Q","K","R","WG","WA","ctl"))
    # Charge the entire RC term against the 76% window, never spend the other 24%.
    # Take zero credit for minimum delay. 100 ns relative uncertainty (hypothesis).
    skew = 100
    setup = (170-s-q-b-skew, 990-s-q-b-skew, 1190-s-k-b-skew,
             2590-s-q-skew, 2190-s-b-skew)
    # GW at register pin. Test 22+38 ns as a scenario, not a guaranteed enable time.
    close = 22+38+g+skew
    margins = (2500-200-a-15-skew, 2500-close-25, 1250-close-15,
               2500-close-5, 2500-(147+s+skew)-7)
    return caps, late, setup, margins


if __name__ == "__main__":
    for name, f in fixtures.items():
        caps, late, setup, margins = screen(f)
        print(name, list(caps.values()), list(late.values()), setup, margins)
        print("R edge ns", [round(t,3) for t in edges(caps["R"], f[-1])])
    assert min(screen(fixtures["short"])[2]) > 0
    assert screen(fixtures["middle"])[2][0] < 0
    assert min(screen(fixtures["middle"])[2][1:]) > 0
    for name in fixtures:
        assert min(screen(fixtures[name])[3]) > 0

    mm, per_mm, pin, fixed, r = fixtures["long"]
    for common in (True, False):
        def left(length):
            if common:
                return screen((length, per_mm, pin, fixed, r))[2][1]
            _, late, setup, _ = screen(fixtures["long"])
            pf = fixed+length*per_mm+pin*loads["R"]
            return setup[1]+late["R"]-ceil(max(edges(pf, r)))
        last = max(i for i in range(mm+1) if left(i) > 0)
        print("common" if common else "R only", last, left(last), left(last+1))
        print([(i,left(i)) for i in (700,738,740,800,811,812,850)])
        assert left(last) > 0 >= left(last+1)
