"""通常書込み 1 語の順序案。版 A の回路を表すものではない。"""
from math import inf


def cycle(cut=inf, detected=inf, *, latched=True, bus_free=True,
          record_ok=True, supply_ok=True, stop_t0=True,
          read_address=0xFF, read_word=0xA55A):
    """WE_n 立下り回数、自動送りの可否。異常からの解除・再試行は別操作。"""
    # 故障注入側だけが断線時刻を知る。永続開放、古い応答の混入なし。
    # 下記 3, 7 は各確認信号が対象の断線点を通過する時刻。
    ack_before = 3 < cut
    ack_after = 7 < cut
    return control(ack_before, ack_after, detected, latched, bus_free,
                   record_ok, supply_ok, stop_t0, read_address, read_word)


def control(ack_before, ack_after, detected, latched, bus_free, record_ok,
            supply_ok, stop_t0, read_address, read_word):
    # 2 最終許可。以降は本体の保持値を使う。断線の検出を常に優先。
    if not (latched and bus_free and record_ok and supply_ok and stop_t0
            and detected > 2):
        return 0, False
    target = (0xFF, 0xA55A)
    # 4 新しい確認への応答。5 で 1 回消費、6 でパルス終端。
    # 要求が残っても再び許可状態には戻らない。
    if not ack_before or detected <= 5:
        return 0, False
    # 8 終端後の別の応答。9 で同番地の読戻しを照合。失敗時は記録を残す。
    return 1, ack_after and detected > 9 and (read_address, read_word) == target
