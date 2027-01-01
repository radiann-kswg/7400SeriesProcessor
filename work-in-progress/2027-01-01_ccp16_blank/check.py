"""数字 8 桁の表示案。符号と接頭辞は別。位置は左から 1〜7、8 は点なし。"""
from itertools import product


def slot(code, permit, point):
    enabled = permit and not (code & 8 and code & 6)
    return enabled, enabled and point


def render(data, position):
    result = ''
    for i, code in enumerate(bytes.fromhex(data).hex(), 1):
        digit, dot = slot(int(code, 16), True, i == position and i < 8)
        result += (code if digit else '_') + ('.' if dot else '')
    return result


if __name__ == '__main__':
    for n, permit, point in product(range(16), (False, True), (False, True)):
        want = (True, point) if permit and n in range(10) else (False, False)
        assert slot(n, permit, point) == want, (n, permit, point)

    examples = [
        ('ffff1500', 8, '____1500'), ('fffffff0', 8, '_______0'),
        ('ffffff14', 8, '______14'), ('14000000', 2, '14.000000'),
        ('99999999', 8, '99999999'), ('00000001', 1, '0.0000001'),
        ('01250000', 1, '0.1250000'), ('ffffffff', 3, '________'),
    ]
    for data, position, want in examples:
        assert render(data, position) == want, (data, position)
    print('64 slots,', len(examples), 'frames OK')
