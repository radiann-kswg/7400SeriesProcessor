"""記録専用 SRAM の 8 バイト。書込み前の制御器と復帰時の読戻しの試験用。"""
from guard import record, restore


def begin(ram, store, address, word, *, retained=False):
    """新規の処理中記録を照合できた場合だけ LOG を発行する。"""
    if restore(ram, retained) != "clean":
        return False
    target = record(address, word)
    # 古い完了印を無効にし、実際に消えたと確かめてからペイロードを触る。
    store(6, 0)
    if ram[6] != 0:
        return False
    for i, byte in enumerate(target):
        store(i, byte)
        if ram[i] != byte:
            return False
    return bytes(ram) == target


def finish(ram, store, read_address, read_word, *, retained=False, pins=None, drained=False, pulse_ok=False, manual=False):
    """有効な再読出し時に呼ぶ。drained は連続監視の待ち完了、manual は復旧照合後の手動解除の縁。"""
    normal = (pins is not None and drained and pulse_ok is True
              and all(pins[s] for s in ("TOKEN", "USED", "WE_n", "LOE_n", "PWE_n", "LBUF_n"))
              and not any(pins[s] for s in ("PROBE", "TRACK", "FIRE")))
    if not retained or not (normal or manual) or read_word is None or read_address is None:
        return False
    if bytes(ram) != record(read_address, read_word):
        return False
    target = record(read_address, read_word, 0xA5)
    for i in (6, 7):
        store(i, target[i])
        if ram[i] != target[i]:
            return False
    return bytes(ram) == target
