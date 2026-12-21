"""保守の受入条件。通常のローダとは独立した仕様モデル。"""
from . import isa
from .netlist import MODELS


class Reload:
    """保守 1 回分。image は試験用の正解表。実際の比較値は呼出し側が供給する。"""

    def __init__(self, program: dict[int, int], *, source_ready=False):
        if any(a not in range(256) or w not in range(65536)
               for a, w in program.items()):
            raise ValueError("番地は 8 bit、命令語は 16 bit")
        halt = isa.encode(isa.JP, isa.COND_HALT, 0)
        self.image = tuple(program.get(a, halt) for a in range(256))
        self._begin(source_ready)

    def _begin(self, source_ready):
        self.source_ready = source_ready
        self.test_writes = self.test_reads = 0
        self.test_failed = False
        self.checked = 0
        self.final_checked = 0
        self.failed = False
        self.repair_started = False
        self.key_up = self.check_up = False
        self.pending = None
        self.phase = "MAINTENANCE"

    @property
    def test_passed(self):
        return self.test_reads == 256 and not self.test_failed

    @staticmethod
    def pattern(a):
        """D66 の候補。下位は送出前の予定番地、上位は 74x240 の反転出力。"""
        if a not in range(256):
            raise ValueError("予定番地は 8 bit")
        inputs = {"~{1G}": 0, "~{2G}": 0}
        for i in range(8):
            inputs[f"{1 + i//4}A{1 + i%4}"] = (a >> i) & 1
        outputs = MODELS["74x240"](inputs)
        high = sum(outputs[f"~{{{1 + i//4}Y{1 + i%4}}}"] << i for i in range(8))
        return (high << 8) | a

    def test_key(self, pressed, address, *, allowed):
        """試験語が整定しても新たな手動押下がなければ書かない。"""
        valid = self.source_ready and address == self.test_writes < 256
        return self._capture(pressed, self.pattern(address) if valid else None, allowed and valid)

    def test_written(self, address, *, written):
        if self.test_writes == 256 or self.pending is None:
            return False
        self.pending = None
        if not written or address != self.test_writes:
            return False
        self.test_writes += 1
        return True

    @staticmethod
    def expected_pattern(planned):
        """D69。読出し周回の予定番地から算出。書込み側の出力も実番地線も使わない。"""
        return (255 - planned) * 256 + planned

    def test_read(self, address, word, *, settled):
        """全試験語を書き終えた後の独立した読出し。失敗後は保守を続ける。"""
        if self.test_writes < 256 or self.test_passed or self.test_failed:
            return False
        if not settled or address != self.test_reads:
            return False
        if word != self.expected_pattern(self.test_reads):
            self.test_failed = True
            return False
        self.test_reads += 1
        return True

    def restart_test(self, *, serviced, source_ready):
        """D67。点検・修理後に復元元を再確認し、保守中のまま試験を最初から行う。"""
        if not (self.test_failed and serviced and source_ready):
            return False
        self.test_writes = self.test_reads = 0
        self.test_failed = self.key_up = False
        return True

    @property
    def registered(self):
        """逐語照合が終了し、読出し専用の最終照合に移った。"""
        return self.checked == len(self.image)

    @property
    def complete(self):
        """最終照合まで全語一致。D55 の手動解除は別に必要。"""
        return self.final_checked == len(self.image) and not self.failed

    def write_key(self, pressed, ld, *, allowed):
        return self._capture(pressed, ld, allowed and self.test_passed and not self.registered)

    def repair_key(self, pressed, address, ld, *, allowed, confirmed):
        """confirmed は一覧で番地と訂正値を確認済みという外部条件。"""
        valid = self.failed and address == self.final_checked and confirmed
        accepted = self._capture(pressed, ld, allowed and valid)
        if accepted is not None:
            self.repair_started = True
            self.check_up = False
        return accepted

    def _capture(self, pressed, ld, allowed):
        """整形後の保守キー。押し続けた要求は次の段階に持ち越さない。"""
        fresh = self.key_up and pressed
        self.key_up = not pressed
        if fresh and allowed and self.pending is None:
            if ld not in range(65536):
                raise ValueError("入力レジスタは 16 bit")
            self.pending = ld
            return ld
        return None

    def verify(self, address, word, *, written, settled):
        """1 回の保守書込みと、その直後の同番地の読戻しを 1 組で評価する。"""
        if not self.test_passed:
            return False
        expected, self.pending = self.pending, None
        target = self.final_checked if self.failed else self.checked
        if expected is None or address != target or not written or not settled:
            return False
        if word != expected:
            return False
        if self.failed:
            self.failed = self.repair_started = False
            self.final_checked = 0
        else:
            self.checked += 1
        return True

    def check_key(self, pressed, address, word, reference, *, read, stopped, settled,
                  confirmed=False, other_key=False):
        """D68。停止 T0 の READ で照合キーを単独操作。入力中は reference=None。"""
        enabled = self.registered and not self.complete and not self.repair_started
        fresh = self.check_up and pressed
        self.check_up = enabled and not pressed and not other_key
        if not (enabled and fresh and stopped and read and settled) or other_key:
            return False
        if self.failed and not confirmed:  # D65 の訂正には一覧と番地の再確認が必要
            return False
        if address != self.final_checked or reference not in range(65536):
            return False
        self.failed = word != reference
        if self.failed:
            return False
        self.final_checked += 1
        return True

    @property
    def released(self):
        return self.phase != "MAINTENANCE"

    @property
    def reset_request(self):
        return self.phase == "RESET"

    @property
    def initializing(self):
        """D76。要求からリセット復帰の確認までを一続きで監視する。"""
        return self.phase in ("RESET", "RECOVER")

    @property
    def init_timeout(self):
        return self.phase == "TIMEOUT"

    @property
    def init_err_led(self):
        """D78。本体の INIT ERR は保持中の初期化異常を示す。"""
        return self.init_timeout

    @property
    def ready_led(self):
        """D75。本体の緑色 LED。pmem の READY とは別。"""
        return self.phase == "READY"

    @property
    def started(self):
        return self.phase == "RUNNING"

    def release(self):
        """新しい手動解除操作 1 回で PC 初期化を要求する。"""
        if not self.complete or self.released:
            return False
        self.phase = "RESET"
        return True

    def return_to_maintenance(self, *, stopped, source_ready):
        """D73 の修正。stopped は RESET 復帰後の停止 T0。前回の照合は無効。"""
        if not stopped or self.phase not in ("WAIT", "READY"):
            return False
        self._begin(source_ready)
        return True

    def start_request(self, want_run, read_ready, initialized, pc, *,
                      rst_n=True, run=False, t0_n=False, expired=False,
                      retry=False, inspected=False):
        """整定した位相と監視入力の変化ごとに呼ぶ。expired は外部の期限到達通知。"""
        if not self.released or self.started:
            return 0
        if self.init_timeout:
            # D79。本体の再試行ボタンは異常保持中だけ有効。異常より前の押下、点検前の押下は破棄する。
            fresh = self.retry_up and retry
            self.retry_up = not retry
            if (fresh and inspected and rst_n and read_ready and not want_run
                    and not run and not t0_n and not expired):
                self.phase = "RESET"
            return 0
        if self.initializing and expired:
            # D77。完了との同時検出は時間切れ優先。RESET 自体では解除しない。
            self.phase = "TIMEOUT"
            self.retry_up = False
            return 0
        if not rst_n:
            # 今回のリセット中に PC のクリアを確認。解除と整定は別に待つ。
            self.phase = "RECOVER" if pc == 0 else "RESET"
            return 0
        if self.reset_request:
            return 0
        if self.phase == "RECOVER":
            if not initialized or pc != 0 or run or t0_n:
                return 0
            self.phase = "WAIT"
        if run:
            # 正規の要求 → RUN 取込み（T0）→ 最初の T0 離脱の順に限る。
            if self.phase == "REQUEST" and not t0_n and pc == 0:
                self.phase = "CAPTURED"
            elif self.phase == "CAPTURED":
                if t0_n:
                    self.phase = "RUNNING"
            else:
                self.phase = "WAIT"
                return 0
            return int(want_run)
        if t0_n or not read_ready or not initialized or pc != 0:
            self.phase = "WAIT"
        elif not want_run:
            self.phase = "READY"
        elif self.phase in ("READY", "REQUEST"):
            self.phase = "REQUEST"
        else:
            self.phase = "WAIT"
        return int(self.phase == "REQUEST")

    def panel_tick(self, loader, *, pc, rst_n, initialized, read_ready, run, t0_n,
                   want_run=False, key=None, write=False, lbuf_n=1, panel_ok=True,
                   expired=False, retry=False, inspected=False):
        """通常操作の入口。保守専用の再登録・修正には上の専用操作を使う。"""
        if self.started:
            return loader.tick(key=key, write=write, want_run=want_run, run=run,
                               lbuf_n=lbuf_n, panel_ok=panel_ok)
        # 通常 WI を保留しない。LOCK のまま両要求を解放して、キー履歴も更新する。
        out = loader.tick(key=key, panel_ok=False)
        safe_read = read_ready and panel_ok and lbuf_n and not write and key is None
        out["run_sw"] = self.start_request(want_run, safe_read, initialized, pc,
                                           rst_n=rst_n, run=run, t0_n=t0_n,
                                           expired=expired, retry=retry, inspected=inspected)
        return out


class Restart:
    """異常・保守解除後から再開までの RUN 要求。入力は整形済みの接点。"""

    def __init__(self):
        self.stop_seen = False

    def sample(self, locked, want_run, read_ready):
        if locked:
            self.stop_seen = False
        elif not want_run:
            self.stop_seen = True
        return int(self.stop_seen and want_run and read_ready)
