"""D134・135 の比較模型。部品や基板の合否を表さない。"""


def j10(start_v, amps, esr_mohm, effective_uf, elapsed_us):
    """定電流で、直前の谷から ESR の段差と放電分を引く。"""
    return start_v - amps * (esr_mohm / 1000 + elapsed_us / effective_uf)


def max_load(start_v, esr_mohm, effective_uf, elapsed_us, extra_drop_v=0):
    """5.00 V に達する電流。逆流や切替損失を評価する前の上限。"""
    return max(0, start_v - 5 - extra_drop_v) / (esr_mohm / 1000 + elapsed_us / effective_uf)


def threshold(upper_k, lower_k, ref_v, ref_ua):
    """U17 の REF が比較点に達する V5S。U14 の動作や遅延は含めない。"""
    return ref_v * (1 + upper_k / lower_k) + upper_k * ref_ua / 1000


def display_masks(samples, required):
    """連続して安定を確認したら現在の OUT 5 を通す。実時間は未定。"""
    if required < 1:
        raise ValueError("安定確認は 1 回以上")
    count = 0
    for stable, mask in samples:
        count = count + 1 if stable else 0
        yield mask if count >= required else 0
