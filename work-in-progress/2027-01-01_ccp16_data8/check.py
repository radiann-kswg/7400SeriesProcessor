"""Compare the independent Wolfram rows on stdin with the existing decimal examples."""
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '2027-01-01_ccp16_display_rule'))
import rule


def compare(row, value, as_integer, *, stored=False):
    num, den, kind, digits, exponent, visible = row
    if stored:
        assert Fraction(value) == Fraction(num, den), (row, value)
    suffix = {0: '', -6: ' µ', -3: ' m', 3: ' K', 6: ' М'}[exponent]
    want = digits + suffix + (f'（有効 {visible} 桁）' if visible else '')
    got = rule.show_d(value, as_integer)
    assert (as_integer, got) == (kind, want), (row, got)


if __name__ == '__main__':
    d39, d42, negative = json.load(sys.stdin)
    for row, (_, start, steps, _, _) in zip(d39, rule.D39, strict=True):
        compare(row, *rule.run(start, steps))
    for row, (_, value, kind, _) in zip(d42, rule.D42, strict=True):
        compare(row, value, kind, stored=True)
    for row, value in zip(negative, ['-99999999', '-1500', '-1500.5', '-1E-13'], strict=True):
        compare(row, rule.D(value), value in ('-99999999', '-1500'), stored=True)
    assert (len(d39), len(d42), len(negative)) == (8, 7, 4)
    print('D39: 8, D42: 7, negative: 4 OK')
