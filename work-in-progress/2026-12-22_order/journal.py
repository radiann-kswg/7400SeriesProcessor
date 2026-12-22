"""記録専用 SRAM の 8 バイト。書込み前の制御器と復帰時の読戻しの試験用。"""
from guard import record, restore


def valid_payload(address, word):
    return type(address) is int and 0 <= address < 256 and type(word) is int and 0 <= word < 65536


def begin(ram, store, address, word, *, retained=False):
    """新規の処理中記録を照合できた場合だけ LOG を発行する。"""
    if not valid_payload(address, word) or restore(ram, retained) != "clean":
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
    normal = (pins is not None and drained is True and pulse_ok is True
              and all(pins.get(s) == 1 for s in ("TOKEN", "USED", "WE_n", "LOE_n", "PWE_n", "LBUF_n"))
              and all(pins.get(s) == 0 for s in ("PROBE", "TRACK", "FIRE")))
    if retained is not True or not (normal or manual is True) or not valid_payload(read_address, read_word):
        return False
    if bytes(ram) != record(read_address, read_word):
        return False
    target = record(read_address, read_word, 0xA5)
    for i in (6, 7):
        store(i, target[i])
        if ram[i] != target[i]:
            return False
    return bytes(ram) == target
