"""版 A の 29 信号での比較。反例を再現する試験は、採用判定と区別する。"""
from fractions import Fraction
from itertools import product
import unittest

from scripts.j1_proposal import allocation
from sim.clock import ClockCard
from sim.loader import Loader
from sim.pmem_card import ProgramCard
from sim.pmem_guard29 import LocalWrite


class Guard29Tests(unittest.TestCase):
    def test_early_request_does_not_start_on_late_grant(self):
        card, guard = ProgramCard(), LocalWrite()
        for loe, pw, old, new in (
            (1, 1, 1, 1),  # READ で ARM
            (1, 0, 1, 1),  # 許可前に要求が L
            (0, 0, 0, 1),  # 後からバスを取得。現行の WE_n は L になる
            (0, 0, 0, 1),
            (0, 1, 1, 1),  # 許可下で要求 H を観測
            (0, 0, 0, 0),
            (0, 0, 0, 0),
            (0, 1, 1, 1),
        ):
            bus = card.cycle(loe_n=loe, pwe_n=pw)
            self.assertEqual((bus["WE_n"], guard.sample(bus)), (old, new))

    def test_all_29_signals(self):
        pins = allocation()["loader"]
        self.assertEqual(len(pins), 64)
        self.assertEqual(pins[60], "NC")
        signals = [n for n in pins if n not in ("NC", "VCC", "GND")]
        self.assertEqual(signals, [f"LA{i}" for i in range(8)] +
                         ["LOE_n", "PWE_n", "LBUF_n"] +
                         [f"PD{i}" for i in range(16)] + ["RUN_SW", "RUN"])

    def test_local_interlocks(self):
        # 観測前の許可履歴がある場合とない場合を、実際の入力順から作る。
        for ce, good, rst, run, tn, loe, pw, armed, seen in product((0, 1), repeat=9):
            if seen and not armed:
                continue  # 一度も ARM が立たずに許可履歴は作れない
            card, guard = ProgramCard(), LocalWrite()
            guard.sample(card.cycle(rst_n=0))
            if armed:
                guard.sample(card.cycle())
            if seen:
                guard.sample(card.cycle(loe_n=0))
            bus = card.cycle(ce2=ce, power_good=good, rst_n=rst, run=run,
                             t0_n=tn, loe_n=loe, pwe_n=pw)
            write = ce and good and rst and armed and not (run or tn or loe or pw)
            self.assertEqual(bus["WE_n"], int(not write))
            self.assertEqual(guard.sample(bus), int(not (write and seen)))
            self.assertFalse(bus["loader_drive"] and bus["ram_drive"])

    def test_fault_and_recovery(self):
        for cause in (dict(ce2=0), dict(power_good=0), dict(rst_n=0),
                      dict(run=1), dict(t0_n=1), dict(loe_n=1)):
            with self.subTest(cause=cause):
                card, guard = ProgramCard(), LocalWrite()

                def sample(loe_n=0, pwe_n=0, **pins):
                    return guard.sample(card.cycle(loe_n=loe_n, pwe_n=pwe_n, **pins))

                self.assertEqual(sample(1, 1), 1)
                self.assertEqual(sample(0, 1), 1)
                self.assertEqual(sample(), 0)
                self.assertEqual(sample(**cause), 1)
                self.assertEqual(sample(), 1)  # 要求を保持しても復帰で再発行しない
                self.assertEqual(sample(1, 1), 1)
                self.assertEqual(sample(0, 1), 1)
                self.assertEqual(sample(), 0)

    def test_write_hold_read_run_and_silent_refusal(self):
        # Loader の panel_ok は固定 True。実際の戻り線は RUN と LBUF_n だけ。
        traces = []
        for fault in (None, "PWR_OK", "PWE_n"):
            card, guard, panel, clk = ProgramCard(), LocalWrite(), Loader(), ClockCard()
            clk.eval(reset=1)
            bus = card.cycle(rst_n=0)
            panel.la, panel.ld = 255, 0xA55A
            observed = []
            for state, key, mode, want, addr, expected_run in (
                ("READ", None, False, False, 255, 0), ("SELECT", None, True, False, 255, 0),
                ("WRITE", None, True, False, 255, 0), ("PULSE", "WI", True, False, 255, 0),
                ("PULSE", "WI", False, True, 255, 0), ("HOLD", None, False, True, 255, 0),
                ("RETURN", None, False, True, 0, 0), ("READ", None, False, True, 0, 1),
            ):
                pins = panel.tick(key=key, write=mode, want_run=want, run=bus["RUN"],
                                  lbuf_n=bus["LBUF_n"])
                self.assertEqual(panel.state, state)
                request = pins.pop("run_sw")
                if fault == "PWE_n":
                    pins["pwe_n"] = 1  # ローダは送信するが、開放した受端では R4 により H
                # WRITE 中の警報は WI までに解除。LOE_n=L のままでは再 ARM しない。
                bus = card.cycle(**pins, power_good=int(not (fault == "PWR_OK" and state == "WRITE")))
                we = guard.sample(bus)
                self.assertEqual(we, bus["WE_n"])
                self.assertEqual(we, int(fault is not None or state != "PULSE"))
                self.assertEqual((panel.la, request), (addr, expected_run))
                observed.append((bus["RUN"], bus["LBUF_n"], bus["ir"], panel.la, request))
                clk.eval(run_sw=request)
                phase = clk.eval(run_sw=request, step=1)
                self.assertEqual((phase["RUN"], phase["T0_n"]), (expected_run, 0))
            clk.eval(run_sw=1)
            self.assertEqual(clk.eval(run_sw=1, step=1)["T0_n"], 1)
            self.assertEqual(card.words, [0] * 255 + [0 if fault else 0xA55A])
            traces.append(observed)
        self.assertEqual(traces[1:], [traces[0]] * 2)  # 未書込みでも +1 して再開

    def test_local_readback_limits(self):
        # STOP のまま同じ番地を表示する比較案。既存の自動送りとは別に評価。
        for initial, never_started, matches in (
            (0, False, True), (0, True, False), (0xA55A, True, True),
        ):
            card, guard = ProgramCard(), LocalWrite()
            card.words[255] = initial
            for loe, pw in ((1, 1), (0, 1), (0, int(never_started)), (0, 1), (1, 1)):
                bus = card.cycle(la=255, data=0xA55A, loe_n=loe, pwe_n=pw)
                self.assertEqual(guard.sample(bus), bus["WE_n"])
            self.assertEqual((bus["ram_drive"], bus["pa"]), (True, 255))
            self.assertEqual(bus["word_led"] == 0xA55A, matches)

    def test_run_feedback_is_not_a_phase_or_read_ack(self):
        # 移行中の RUN=L、T0_n=H と停止 T0。パネルがその瞬間を標本化した仮定。
        for tn in (1, 0):
            bus = ProgramCard().cycle(run=0, t0_n=tn)
            panel = Loader()
            request = panel.tick(want_run=True, run=bus["RUN"], lbuf_n=bus["LBUF_n"])
            self.assertEqual((bus["LBUF_n"], panel.state, request["run_sw"]), (1, "READ", 1))

        # 本体は停止中でも、戻り線を H と読めば READ を経ずに RUN を要求し得る。
        panel, clk = Loader(), ClockCard()
        clk.eval(reset=1)
        pins = panel.tick(run=1, want_run=True, key="WI", write=True)
        self.assertEqual((panel.state, pins["run_sw"]), ("LOCK", 1))
        clk.eval(run_sw=pins["run_sw"])
        self.assertEqual(clk.eval(run_sw=pins["run_sw"], step=1)["RUN"], 1)

    def test_open_bit_indistinguishable_from_another_valid_word(self):
        for prefix, width in (("LA", 8), ("PD", 16)):
            for bit in range(width):
                traces = []
                for broken in (False, True):
                    card, guard = ProgramCard(), LocalWrite()
                    if prefix == "PD":
                        rn = card.pin[f"RN{4 + bit // 8}"]
                        self.assertEqual((rn["1"], rn[str(2 + bit % 8)]), ("VCC", f"PD{bit}"))
                    # 送端は正常なら対象ビット 1、断線なら 0。開放時 H の場合だけを比較。
                    # LA にプルアップの保証はない。PD は RN4・5 で H に整定したと仮定。
                    sent = 0 if broken else 1 << bit
                    received = (sent | (1 << bit)) if broken else sent
                    addr = received if prefix == "LA" else 0
                    data = received if prefix == "PD" else 0xA55A
                    self.assertEqual(received != sent, broken)
                    trace = []
                    for loe, pw in ((1, 1), (0, 1), (0, 0)):
                        bus = card.cycle(la=addr, data=data, loe_n=loe, pwe_n=pw)
                        candidate = guard.sample(bus)
                        self.assertEqual((bus["WE_n"], candidate), (pw, pw))
                        trace.append((bus, candidate))
                    self.assertEqual((bus["pa"], bus["ir"]), (addr, data))
                    self.assertEqual(card.words[addr], data)
                    traces.append(trace)
                self.assertEqual(traces[0], traces[1])

    def test_return_open_after_request_left_panel(self):
        # J12.23 は本体→パネル。WI 送出後、要求が pmem に届く前に開放。
        # 受端は直ちに H になり、次のパネル判定で停止する有利な例。
        results = []
        for broken in (False, True):
            card, guard, panel = ProgramCard(), LocalWrite(), Loader()
            bus = card.cycle(rst_n=0)
            panel.la, panel.ld = 255, 0xA55A
            for mode in (False, True, True):
                pins = panel.tick(write=mode, run=bus["RUN"], lbuf_n=bus["LBUF_n"])
                self.assertEqual(pins.pop("run_sw"), 0)
                bus = card.cycle(**pins)
                self.assertEqual((bus["WE_n"], guard.sample(bus)), (1, 1))
            sent = panel.tick(write=True, key="WI", run=bus["RUN"], lbuf_n=bus["LBUF_n"])
            self.assertEqual((sent.pop("run_sw"), sent["pwe_n"]), (0, 0))
            # 送出済みの要求はまだ到着前。分岐点より先の断線は U12.5 に戻らない。
            at_panel = 1 if broken else bus["LBUF_n"]
            self.assertEqual((bus["LBUF_n"], bus["PWE_n"], bus["WE_n"]), (0, 1, 1))
            arrived = card.cycle(**sent)
            results.append((at_panel, arrived["LBUF_n"], arrived["WE_n"], guard.sample(arrived)))
            after = panel.tick(write=True, key="WI", run=arrived["RUN"], lbuf_n=at_panel)
            self.assertEqual(after["pwe_n"], int(broken))
        self.assertEqual(results, [(0, 0, 0, 0), (1, 0, 0, 0)])

    def test_d50_delayed_notice_at_last_gate(self):
        # 仮想の最終ゲート。検出と同時に禁止でき、同着でも禁止を優先する。
        # 単位は任意。実機の遅延値でも SRAM 書込みの成否でもない。
        card, guard = ProgramCard(), LocalWrite()
        guard.sample(card.cycle(loe_n=1, pwe_n=1))
        before = guard.sample(card.cycle(loe_n=0, pwe_n=1))
        request = guard.sample(card.cycle(loe_n=0, pwe_n=0))
        self.assertEqual((before, request), (1, 0))
        for start, delay in product((1, 10, 10**6), (Fraction(1, 1000), 1, 100)):
            with self.subTest(start=start, delay=delay):
                def we_at_start(opened):
                    return int(request or opened + delay <= start)

                # 正常時は書込み可能。開始後の断線は D51 の範囲。
                self.assertEqual(we_at_start(start + 1), 0)
                if delay < start:
                    self.assertEqual(we_at_start(start - delay), 1)
                opened = start - Fraction(min(start, delay), 2)
                self.assertLess(0, opened)
                self.assertLess(opened, start)
                self.assertLess(start, opened + delay)
                # D50 不合格の再現。断線後でも、通知が未着なら H → L。
                self.assertEqual((before, we_at_start(opened)), (1, 0))

    def test_pwe_interruption_and_recontact(self):
        # 送端は WI 継続。J12.21 の開放で R4 が受端を H にし、再接触で L。
        card, guard = ProgramCard(), LocalWrite()
        self.assertEqual(card.pin["R4"], {"1": "VCC", "2": "PWE_n"})
        guard.sample(card.cycle())
        levels = []
        for connected, request in ((True, 1), (True, 0), (False, 0), (True, 0)):
            bus = card.cycle(loe_n=0, pwe_n=request if connected else 1)
            levels.append((bus["WE_n"], guard.sample(bus)))
        self.assertEqual(levels, [(1, 1), (0, 0), (1, 1), (0, 0)])
