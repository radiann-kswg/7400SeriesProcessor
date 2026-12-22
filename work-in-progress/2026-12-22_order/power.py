"""D118〜120 の設定可能範囲。mV、mΩ、A。部品の保証値を仮定しない。"""
from math import isclose

LEFT, RIGHT = 1.530 + .380, .910 + .500
TOL = .016


def drops(contact):
    cable = 21 * .35 + 2 * contact
    j10 = 4.3 + 1.7 + .500 * (5.68 + 1.83)
    far = LEFT * (cable + 15.1 / 1.530)
    old_j10 = RIGHT * cable + j10 + (LEFT + RIGHT) * 1.0
    return j10, far, old_j10


def location(split, contact):
    """D138。小基板は左右へ個別給電。直載せ時の J10 は従来の局所配線。"""
    cable = 21 * .35 + 2 * contact
    j10 = 11.8 + RIGHT * cable if split else drops(contact)[0]
    return j10, (LEFT + .12) * (cable + 15.1 / 1.530)


def window(pp, j10=10, far=110, tol=TOL):
    lower = max(5000 + j10, 4750 + far)
    return (lower + pp / 2) / (1 - tol), (5250 - pp / 2) / (1 + tol)


if __name__ == '__main__':
    for contact in (10, 20):
        near, far, old = drops(contact)
        print(f'contact {contact}: J10 {near:.3f}, left {far:.3f}, old J10 {old:.3f}')
        assert near <= 10 and far <= 110
        assert window(55, old, 0)[0] > window(55)[1]
    for pp in (30, 55, 75, 105):
        low, high = window(pp)
        print(f'{pp} mVpp: {low:.4f} .. {high:.4f}, width {high-low:.4f}')
        assert (low <= high) == (pp < 105)
    valley, peak = 5130 * (1 - TOL) - 27.5, 5130 * (1 + TOL) + 27.5
    assert isclose(valley - 10 - 5000, 10.42) and isclose(5250 - peak, 10.42)
    assert valley - 110 > 4750
    for ua in (35, 100, 135):
        print(f'{ua} uA: {92*24*ua/1000:.2f} mAh, R10 {231*ua/1000:.3f} mV')
