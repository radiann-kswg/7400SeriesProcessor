"""保守の仕様を、ローダと整定後の pmem・pc・clk モデルで検査する。"""
from copy import copy
from itertools import product
import unittest

from sim.asm import assemble
from sim.clock import ClockCard
from sim.loader import Loader
from sim.maintenance import Reload, Restart
from sim.netlist import Card
from sim.pmem_card import ProgramCard


class MaintenanceTests(unittest.TestCase):
    def preflight(self, program, mask=0, stuck=0):
        check = Reload(program, source_ready=True)
        ram = [0] * 256
        for address in range(256):
            word = ((255 - address) << 8) | address
            self.assertFalse(check.test_read(address, word, settled=True))
            self.assertIsNone(check.test_key(False, address, allowed=True))
            self.assertEqual(check.test_key(True, address, allowed=True), word)
            ram[(address & ~mask) | stuck] = word
            self.assertTrue(check.test_written(address, written=True))
            self.assertIsNone(check.test_key(True, address + 1, allowed=True))
        self.assertFalse(check.test_read(0, 0xFF00, settled=False))
        self.assertFalse(check.test_read(1, 0xFE01, settled=True))
        for a in range(256):
            if not check.test_read(a, ram[(a & ~mask) | stuck], settled=True):
                break
        self.assertEqual(check.test_passed, mask == 0)
        self.assertFalse(check.release())
        return check

    def test_destructive_test_needs_recoverable_source_and_new_press(self):
        check = Reload({})
        for pressed in (False, True):
            self.assertIsNone(check.test_key(pressed, 0, allowed=True))
            self.assertIsNone(check.write_key(pressed, 0, allowed=True))
        check = Reload({}, source_ready=True)
        for pressed, address, allowed in ((True, 0, True), (False, 0, True),
                                          (True, 1, True), (False, 0, True),
                                          (True, 0, False), (True, 0, True)):
            self.assertIsNone(check.test_key(pressed, address, allowed=allowed))
        self.assertFalse(check.test_written(0, written=True))
        check.test_key(False, 0, allowed=True)
        self.assertEqual(check.test_key(True, 0, allowed=True), 0xFF00)
        self.assertFalse(check.test_written(0, written=False))
        self.assertFalse(check.test_read(0, 0xFF00, settled=True))
        self.assertIsNone(check.write_key(False, 0, allowed=True))
        self.assertIsNone(check.write_key(True, 0, allowed=True))

    def test_stuck_address_blocks_registration_even_for_equal_data(self):
        for bit in range(8):
            for stuck in (0, 1 << bit):
                check = self.preflight({}, 1 << bit, stuck)
                self.assertTrue(check.test_failed)
                self.assertFalse(check.test_read(0, 0xFF00, settled=True))
                for pressed in (False, True):
                    self.assertIsNone(check.write_key(pressed, 0xFF00, allowed=True))
                self.assertFalse(check.start_request(True, True, True, 0))

    def test_service_restarts_both_passes_after_failure_at_ff(self):
        check = Reload({}, source_ready=True)
        for attempt in range(2):
            for a in range(256):
                self.assertFalse(check.test_passed)
                self.assertFalse(check.test_read(a, check.pattern(a), settled=True))
                self.assertIsNone(check.test_key(False, a, allowed=True))
                word = check.test_key(True, a, allowed=True)
                self.assertEqual(word, (255 - a) * 256 + a)
                self.assertTrue(check.test_written(a, written=True))
                self.assertIsNone(check.test_key(True, a + 1, allowed=True))
            for a in range(256):
                failed = attempt == 0 and a == 255
                self.assertFalse(check.test_passed)
                self.assertEqual(check.test_read(a, check.pattern(a) ^ int(failed),
                                                 settled=True), not failed)
            if attempt == 0:
                self.assertTrue(check.test_failed)
                self.assertFalse(check.restart_test(serviced=False, source_ready=True))
                self.assertFalse(check.restart_test(serviced=True, source_ready=False))
                self.assertFalse(check.test_read(255, 0x00FF, settled=True))
                self.assertTrue(check.restart_test(serviced=True, source_ready=True))
                self.assertEqual((check.test_writes, check.test_reads), (0, 0))
                self.assertIsNone(check.test_key(True, 0, allowed=True))
                self.assertFalse(check.test_read(255, 0x00FF, settled=True))
        self.assertTrue(check.test_passed)
        self.assertFalse(check.restart_test(serviced=True, source_ready=True))
        self.assertFalse(check.release())
        self.assertFalse(check.start_request(True, True, True, 0))

    def test_generated_patterns_use_only_manual_writes_then_read_back(self):
        check, card = Reload({}, source_ready=True), ProgramCard()
        card.cycle()
        for a in range(256):
            self.assertIsNone(check.test_key(False, a, allowed=True))
            self.assertEqual(card.cycle(la=a)["WE_n"], 1)
            word = check.test_key(True, a, allowed=True)
            self.assertEqual(word, (255 - a) * 256 + a)
            card.cycle(la=a, data=word, loe_n=0)
            w = card.cycle(la=a, data=word, loe_n=0, pwe_n=0)
            self.assertEqual(card.cycle(la=a, data=word, loe_n=0)["WE_n"], 1)
            self.assertTrue(check.test_written(a, written=w["WE_n"] == 0))
            self.assertIsNone(check.test_key(True, a + 1, allowed=True))
        for a in range(256):
            r = card.cycle(la=a)
            self.assertEqual(r["WE_n"], 1)
            self.assertTrue(check.test_read(a, r["ir"], settled=r["ram_drive"]))
        self.assertTrue(check.test_passed)

    def test_image_preserves_used_words_including_zero(self):
        image = Reload({0: 0, 255: 0x1234}).image
        self.assertEqual(image, (0,) + (0xFF00,) * 254 + (0x1234,))
        self.assertEqual(assemble("HLT"), [0xFF00])
        for invalid in ({256: 0}, {-1: 1}, {1: 65536}, {0: -1}):
            with self.assertRaises(ValueError):
                Reload(invalid)

    def test_no_skip_or_wrap(self):
        check = self.preflight({0: 0xA55A})

        def verify(address, data, written=True, settled=True):
            if not check.registered:
                self.press(check, check.image[check.checked])
            return check.verify(address, data, written=written, settled=settled)

        for i in range(256):
            word = check.image[i]
            for bit in range(16):
                self.assertFalse(verify(i, word ^ (1 << bit)))
            self.assertFalse(verify(i, word, written=False))
            self.assertFalse(verify(i, word, settled=False))
            self.assertFalse(verify((i + 1) % 256, word))
            self.assertFalse(check.registered)
            self.assertTrue(verify(i, word))
            self.assertFalse(check.verify(i, word, written=True, settled=True))
            self.assertEqual(check.registered, i == 255)
        self.assertFalse(verify(0, 0xA55A))
        self.assertFalse(check.complete)

    def press(self, check, ld):
        self.assertIsNone(check.write_key(False, ld, allowed=True))
        self.assertEqual(check.write_key(True, ld, allowed=True), ld)

    def test_held_key_and_late_permission_never_start_a_write(self):
        check = self.preflight({})
        for pressed, allowed in ((True, True), (False, True), (True, False), (True, True)):
            self.assertIsNone(check.write_key(pressed, 0xFF00, allowed=allowed))
        self.assertFalse(check.verify(0, 0xFF00, written=True, settled=True))
        self.press(check, 0xFF00)
        self.assertIsNone(check.write_key(False, 0, allowed=True))
        self.assertIsNone(check.write_key(True, 0, allowed=True))
        self.assertTrue(check.verify(0, 0xFF00, written=True, settled=True))
        self.assertIsNone(check.write_key(True, 0xFF00, allowed=True))
        self.assertFalse(check.verify(1, 0xFF00, written=True, settled=True))
        self.press(check, 0xFF00)
        self.assertTrue(check.verify(1, 0xFF00, written=True, settled=True))

    def run_reload(self, stuck_mask=0):
        program = assemble("LDI 0x42\nOUT 8\nHLT")
        check = self.preflight(dict(enumerate(program)))
        loader = Loader()
        loader.tick()
        card = ProgramCard()
        card.cycle()
        for requested, expected in enumerate(check.image):
            # 02 の FF00 を保持したまま、03〜FF に 253 回手動で書く。
            if requested < len(program):
                for digit in f"{program[requested]:04X}":
                    loader.tick(key=int(digit, 16))
                    loader.tick()
            self.assertEqual(loader.ld, expected)
            self.press(check, loader.ld)
            # LA の 1 本を両方向とも L に固定する故障注入。開放電位は仮定しない。
            la = requested & ~stuck_mask
            card.cycle(la=la, data=expected, loe_n=0)
            write = card.cycle(la=la, data=expected, loe_n=0, pwe_n=0)
            card.cycle(la=la, data=expected, loe_n=0)
            read = card.cycle(la=la)
            self.assertTrue(check.verify(requested, read["ir"],
                                         written=write["WE_n"] == 0,
                                         settled=read["ram_drive"]))
            self.assertIsNone(check.write_key(True, loader.ld, allowed=True))
        self.assertTrue(check.registered)
        self.assertFalse(check.release())
        self.assertEqual(list(check.image), program + [0xFF00] * 253)
        return card, check

    def compare(self, check, address, word, reference, *, settled, confirmed=False):
        """専用キーを 1 回押す。前の押下を解放してから、今回の値を確定。"""
        self.assertFalse(check.check_key(False, address, word, reference,
                                         read=True, stopped=True, settled=settled,
                                         confirmed=confirmed))
        return check.check_key(True, address, word, reference,
                               read=True, stopped=True, settled=settled, confirmed=confirmed)

    def test_check_key_cannot_repeat_or_wait_for_ready(self):
        card, check = self.run_reload()
        before = tuple(card.words)

        def key(down, a, read=True, stopped=True, other_key=False):
            return check.check_key(down, a, card.words[a], check.image[a],
                                   read=read, stopped=stopped, settled=True, other_key=other_key)

        self.assertFalse(key(True, 0))  # 入り口で押しっぱなし
        for bad in (dict(read=False), dict(stopped=False), dict(other_key=True)):
            self.assertFalse(key(False, 0))
            self.assertFalse(key(True, 0, **bad))
            self.assertFalse(key(True, 0))
        self.assertFalse(key(False, 0))
        self.assertFalse(check.check_key(True, 0, card.words[0], None,
                                         read=True, stopped=True, settled=True))
        self.assertFalse(key(True, 0))
        for a in range(256):
            self.assertFalse(key(False, a))
            self.assertEqual(check.final_checked, a)
            self.assertTrue(key(True, a))
            self.assertFalse(key(True, (a + 1) & 255))
            self.assertEqual(check.final_checked, a + 1)
            self.assertIsNone(check.pending)
        self.assertEqual(tuple(card.words), before)
        self.assertFalse(check.released)

    def test_faulty_generator_does_not_supply_its_own_reference(self):
        for bit in range(16):
            check = Reload({}, source_ready=True)
            check.pattern = lambda a: ((255 - a) * 256 + a) ^ (1 << bit)
            for a in range(256):
                check.test_key(False, a, allowed=True)
                word = check.test_key(True, a, allowed=True)
                self.assertNotEqual(word, check.expected_pattern(a))
                self.assertTrue(check.test_written(a, written=True))
            self.assertFalse(check.test_read(0, check.pattern(0), settled=True))
            self.assertTrue(check.test_failed)
            self.assertFalse(check.release())

    def final_pass(self):
        card, check = self.run_reload()
        for a, value in enumerate(check.image):
            self.assertTrue(self.compare(check, a, card.words[a], value, settled=True))
        return card, check

    def test_only_manual_release_requests_a_fresh_reset(self):
        _, check = self.final_pass()
        self.assertFalse(check.reset_request)
        self.assertFalse(check.start_request(False, True, True, 0, rst_n=False))
        self.assertTrue(check.release())
        self.assertFalse(check.release())
        self.assertTrue(check.reset_request)
        for want in (False, True):
            self.assertFalse(check.start_request(want, True, True, 0))
            self.assertFalse(check.ready_led)  # PC が元々 00 でも前回の初期化は使わない
        self.assertFalse(check.start_request(False, True, True, 1, rst_n=False))
        self.assertTrue(check.reset_request)
        self.assertFalse(check.start_request(False, True, True, 0, rst_n=False))
        self.assertFalse(check.reset_request)
        self.assertFalse(check.ready_led)
        for read, init, pc in ((0,1,0), (1,0,0), (1,1,1), (1,1,255)):
            self.assertFalse(check.start_request(False, True, True, 0))
            self.assertTrue(check.ready_led)
            self.assertFalse(check.start_request(False, read, init, pc))
            self.assertFalse(check.ready_led)
            self.assertFalse(check.start_request(True, True, True, 0))
            self.assertFalse(check.ready_led)

    def test_automatic_reset_ready_and_write_lock_to_first_execution(self):
        card, check = self.final_pass()
        original = tuple(card.words)
        clk, pc, panel = ClockCard(), Card("pc"), Loader()
        pins = {f"IR{i}": 0xAD >> i & 1 for i in range(8)}

        def address(rst_n, edge=0):
            n = pc.eval(dict(pins, PCK=edge, PC_EN=0, PC_LD_n=0, RST_n=rst_n))
            return sum(n[f"PC{i}"] << i for i in range(8))

        address(1)
        self.assertEqual(address(1, 1), 0xAD)
        self.assertTrue(check.release())
        state = clk.eval(reset=int(check.reset_request))
        self.assertEqual((state["RST_n"], address(state["RST_n"])), (0, 0))

        def sample(want, wi=False, stable=True):
            r = check.panel_tick(panel, pc=address(state["RST_n"]),
                                 rst_n=state["RST_n"], initialized=stable, read_ready=stable,
                                 run=state["RUN"], t0_n=state["T0_n"], want_run=want,
                                 key="WI" if wi else None, write=wi)
            self.assertEqual((r["loe_n"], r["pwe_n"]), (1, 1))
            m = card.cycle(run=state["RUN"], t0_n=state["T0_n"], rst_n=state["RST_n"],
                           la=r["la"], loe_n=r["loe_n"], pwe_n=r["pwe_n"], data=r["data"])
            self.assertEqual(m["WE_n"], 1)
            self.assertEqual(tuple(card.words), original)
            return r["run_sw"]

        self.assertFalse(sample(True, wi=True))
        self.assertFalse(check.reset_request)
        state = clk.eval(reset=int(check.reset_request))
        self.assertFalse(sample(True, stable=False))
        self.assertFalse(sample(True))
        self.assertFalse(sample(False))
        self.assertTrue(check.ready_led)
        self.assertFalse(sample(False, wi=True))
        self.assertFalse(check.ready_led)
        self.assertFalse(sample(False))
        self.assertTrue(sample(True))
        self.assertFalse(check.started)  # 要求だけでは実行にならない
        self.assertFalse(sample(True, wi=True))
        self.assertFalse(sample(True))
        self.assertFalse(sample(False))
        req = sample(True)
        for t0_n in (0, 1):
            clk.eval(run_sw=req)
            state = clk.eval(step=1, run_sw=req)
            self.assertEqual((state["RUN"], state["T0_n"]), (1, t0_n))
            req = sample(True, wi=True)
            self.assertFalse(check.ready_led)
            self.assertEqual(check.started, bool(t0_n))
        self.assertFalse(check.release())

        # 初回実行後も WI を押したままでは再開しない。通常の READ を経て押し直す。
        def stopped(**inputs):
            return check.panel_tick(panel, pc=1, rst_n=True, initialized=True,
                                    read_ready=True, run=False, t0_n=False, **inputs)

        self.assertEqual(stopped(write=True, key="WI")["pwe_n"], 1)
        self.assertEqual(stopped()["pwe_n"], 1)
        self.assertEqual(stopped(write=True)["loe_n"], 0)
        self.assertEqual(stopped(write=True, lbuf_n=0)["pwe_n"], 1)
        self.assertEqual(stopped(write=True, key="WI", lbuf_n=0)["pwe_n"], 0)

    def test_return_for_correction_discards_the_previous_pass(self):
        _, check = self.final_pass()
        self.assertTrue(check.release())
        self.assertFalse(check.return_to_maintenance(stopped=True, source_ready=True))
        check.start_request(False, True, False, 0, rst_n=False)
        check.start_request(False, True, True, 0)
        self.assertTrue(check.ready_led)
        self.assertFalse(check.return_to_maintenance(stopped=False, source_ready=True))
        self.assertTrue(check.return_to_maintenance(stopped=True, source_ready=True))
        self.assertFalse(check.ready_led or check.released or check.complete)
        self.assertFalse(check.test_passed or check.registered or check.release())
        self.assertIsNone(check.test_key(True, 0, allowed=True))
        self.assertIsNone(check.test_key(False, 0, allowed=True))
        self.assertEqual(check.test_key(True, 0, allowed=True), 0xFF00)

    def test_init_timeout_locks_panel_even_if_reset_finishes_late(self):
        card, check = self.final_pass()
        panel, clk = Loader(), ClockCard()
        original = tuple(card.words)
        self.assertTrue(check.release())
        self.assertTrue(check.initializing)
        # リセットが届かずに期限到達。後から RESET が来ても保守解除のやり直しは不可。
        self.assertFalse(check.start_request(True, True, False, 0xAD, expired=True))
        self.assertTrue(check.init_timeout)
        self.assertFalse(check.initializing or check.reset_request or check.release())
        self.assertFalse(check.return_to_maintenance(stopped=True, source_ready=True))
        for reset, want, wi in [(1,0,0), (0,0,0), (0,1,0), (0,0,1), (0,1,1)]:
            state = clk.eval(reset=reset)
            r = check.panel_tick(panel, pc=0, rst_n=state["RST_n"], initialized=True,
                                 read_ready=True, run=state["RUN"], t0_n=state["T0_n"],
                                 want_run=want, key="WI" if wi else None, write=wi)
            self.assertEqual((r["run_sw"], r["loe_n"], r["pwe_n"]), (0, 1, 1))
            self.assertEqual(clk.eval(step=1, run_sw=r["run_sw"], reset=reset)["RUN"], 0)
            mem = card.cycle(run=state["RUN"], t0_n=state["T0_n"], rst_n=state["RST_n"],
                             la=r["la"], loe_n=r["loe_n"], pwe_n=r["pwe_n"], data=r["data"])
            self.assertEqual(mem["WE_n"], 1)
            self.assertTrue(check.init_timeout)
            self.assertFalse(check.ready_led or check.started)
        self.assertEqual(tuple(card.words), original)

    def test_retry_is_inert_outside_timeout(self):
        _, check = self.final_pass()
        # 専用ボタンは保守解除・通常 RESET・RUN のどれも兼ねない。
        def press():
            return check.start_request(False, True, True, 0, retry=True)

        self.assertFalse(press())
        self.assertFalse(check.released)
        check.release()
        self.assertFalse(press())
        self.assertTrue(check.reset_request)
        check.start_request(False, True, False, 0, rst_n=False)
        check.start_request(False, True, True, 0)
        self.assertTrue(check.ready_led)
        self.assertFalse(press())
        self.assertTrue(check.ready_led)
        self.assertFalse(check.reset_request)
        self.assertTrue(check.start_request(True, True, True, 0, retry=True))

    def test_timeout_indication_and_held_button_across_two_attempts(self):
        _, check = self.final_pass()

        def sample(err, ready=False, **changes):
            args = dict(want_run=False, read_ready=True, initialized=True, pc=0,
                        retry=True)
            args.update(changes)
            self.assertFalse(check.start_request(**args))
            self.assertEqual((check.init_err_led, check.ready_led), (err, ready))

        check.release()
        sample(False, rst_n=False)
        sample(True, expired=True)  # 完了と同時。押し続けているボタンは無効。
        sample(True)
        sample(True, rst_n=False)
        self.assertFalse(check.release())
        sample(True, retry=False)
        sample(False)
        self.assertTrue(check.reset_request)
        sample(False, rst_n=False)
        sample(True, expired=True)
        for _ in range(4):
            sample(True)
            self.assertFalse(check.reset_request)
        sample(True, retry=False)
        sample(False)
        self.assertTrue(check.reset_request)
        sample(False, rst_n=False, retry=False)
        sample(False, ready=True, retry=False)

    def test_retry_button_is_the_only_inspection_acknowledgement(self):
        _, fault = self.final_pass()
        fault.release()
        fault.start_request(False, True, False, 1, expired=True)
        fault.start_request(False, True, False, 1)  # 異常後にボタン解放を確認
        for bits in product((False, True), repeat=10):
            rst, read, ok, buf, run, t0n, sw, write, other, expired = bits
            check = copy(fault)
            outputs = check.panel_tick(
                Loader(), pc=1, rst_n=rst, initialized=False, read_ready=read,
                run=run, t0_n=t0n, want_run=sw, panel_ok=ok, lbuf_n=buf,
                write=write, key="WI" if other else None, expired=expired, retry=True)
            accept = bits == (True, True, True, True, False, False, False, False, False, False)
            self.assertEqual(check.reset_request, accept, bits)
            self.assertEqual((check.init_err_led, check.ready_led), (not accept, False), bits)
            self.assertEqual((outputs["run_sw"], outputs["loe_n"], outputs["pwe_n"]),
                             (0, 1, 1), bits)
            if not accept:  # 条件が戻っても、押し続けでは再試行を受理しない
                self.assertFalse(check.start_request(False, True, True, 0, retry=True))
                self.assertTrue(check.init_err_led)

    def test_retry_needs_new_press_and_fresh_reset(self):
        _, check = self.final_pass()
        check.release()
        panel = Loader()

        def sample(**changes):
            signals = dict(pc=0, rst_n=True, initialized=True, read_ready=True,
                           run=False, t0_n=False)
            signals.update(changes)
            out = check.panel_tick(panel, **signals)
            self.assertEqual((out["loe_n"], out["pwe_n"]), (1, 1))
            return out["run_sw"]

        sample(rst_n=False)
        self.assertTrue(check.initializing)
        self.assertFalse(check.reset_request)
        sample(expired=True, retry=True)  # 期限と復帰が同時なら期限優先
        sample(retry=True)
        self.assertTrue(check.init_timeout)
        for blocked in (dict(read_ready=False), dict(want_run=True), dict(rst_n=False),
                        dict(run=True), dict(t0_n=True), dict(write=True, key="WI")):
            sample()
            self.assertFalse(sample(retry=True, **blocked))
            self.assertFalse(sample(retry=True))  # 無効な押下を持ち越さない
            self.assertTrue(check.init_timeout)
        sample()
        self.assertFalse(sample(retry=True))
        self.assertTrue(check.reset_request)
        sample()
        self.assertFalse(check.ready_led)
        sample(rst_n=False)
        sample(initialized=False, expired=True)  # 再試行も時間切れ
        self.assertTrue(check.init_timeout)
        sample()
        sample(retry=True)
        self.assertTrue(check.reset_request)
        sample(rst_n=False)
        self.assertFalse(sample(want_run=True))
        self.assertFalse(check.ready_led or check.init_timeout)
        sample()
        self.assertTrue(check.ready_led)
        self.assertTrue(sample(want_run=True))

    def test_deadline_covers_pc_recovery_but_not_operator_wait(self):
        _, check = self.final_pass()
        check.release()
        check.start_request(False, False, False, 0, rst_n=False)
        check.start_request(False, False, True, 0)
        self.assertFalse(check.initializing or check.ready_led)
        self.assertFalse(check.start_request(True, False, True, 0, expired=True))
        self.assertFalse(check.start_request(True, True, True, 0))
        self.assertFalse(check.init_timeout or check.ready_led)
        check.start_request(False, True, True, 0)
        self.assertTrue(check.ready_led)
        check.start_request(False, True, False, 0, rst_n=False)
        check.start_request(False, True, True, 1, expired=True)
        self.assertTrue(check.init_timeout)
        self.assertFalse(check.ready_led)

    def test_spurious_run_or_interrupted_start_never_unlocks_writes(self):
        _, check = self.final_pass()
        check.release()
        check.start_request(False, True, True, 0, rst_n=False)
        for t0_n in (0, 1):
            self.assertFalse(check.start_request(True, True, True, 0, run=True, t0_n=t0_n))
        self.assertFalse(check.started)
        check.start_request(False, True, True, 0)
        self.assertTrue(check.start_request(True, True, True, 0))
        self.assertTrue(check.start_request(True, True, True, 0, run=True))
        self.assertFalse(check.start_request(True, True, True, 0, rst_n=False))
        self.assertFalse(check.start_request(True, True, True, 0, run=True, t0_n=1))
        self.assertFalse(check.started)

    def test_readback_at_all_addresses(self):
        card, check = self.run_reload()
        self.assertEqual(tuple(card.words), check.image)
        for address in range(256):
            read = card.cycle(la=address)
            self.assertEqual((read["WE_n"], read["ram_drive"]), (1, True))
            self.assertFalse(check.release())
            expected = check.image[address]
            self.assertFalse(self.compare(check, address, read["ir"], expected, settled=False))
            self.assertFalse(self.compare(check, address ^ 1, read["ir"], expected, settled=True))
            self.assertTrue(self.compare(check, address, read["ir"], expected, settled=True))
            self.assertFalse(self.compare(check, address, read["ir"], expected, settled=True))
            self.assertEqual(check.complete, address == 255)
        self.assertEqual(tuple(card.words), check.image)
        self.assertFalse(check.start_request(False, True, True, 0))
        self.assertFalse(check.start_request(True, True, True, 0))
        self.assertTrue(check.release())
        self.assertFalse(check.start_request(False, False, False, 0, rst_n=False))
        self.assertFalse(check.start_request(True, True, True, 0))
        self.assertFalse(check.start_request(False, True, True, 0))
        self.assertFalse(check.start_request(True, False, True, 0))
        self.assertFalse(check.start_request(True, True, False, 0))
        for pc in range(1, 256):
            self.assertFalse(check.start_request(True, True, True, pc))
        self.assertFalse(check.start_request(True, True, True, 0))
        for read, initialized, pc in [(0,1,0), (1,0,0), (1,1,1), (0,0,255)]:
            self.assertFalse(check.start_request(False, True, True, 0))
            self.assertFalse(check.start_request(True, read, initialized, pc))
            self.assertFalse(check.start_request(True, True, True, 0))
            self.assertFalse(check.start_request(False, read, initialized, pc))
            self.assertFalse(check.start_request(True, True, True, 0))
        self.assertFalse(check.start_request(False, True, True, 0))
        self.assertTrue(check.start_request(True, True, True, 0))
        self.assertEqual(card.cycle(la=255, pc=0, run=1)["ir"], 0x0A42)

    def test_wrong_input_at_ff_passes_immediate_but_blocks_release(self):
        check = self.preflight({0: 0})
        self.assertFalse(self.compare(check, 0, 0, 0, settled=True))
        for i in range(256):
            entered = check.image[i] ^ int(i == 255)
            self.press(check, entered)
            self.assertTrue(check.verify(i, entered, written=True, settled=True))
        for i in range(255):
            self.assertTrue(self.compare(check, i, check.image[i], check.image[i], settled=True))
        self.assertIsNone(check.write_key(False, 0xFF00, allowed=True))
        self.assertIsNone(check.write_key(True, 0xFF00, allowed=True))
        self.assertFalse(self.compare(check, 255, 0xFF01, 0xFF00, settled=True))
        self.assertTrue(check.failed)
        self.assertFalse(self.compare(check, 255, 0xFF00, 0xFF00, settled=True))
        self.assertFalse(check.release())
        self.assertFalse(check.start_request(False, True, True, 0))
        self.assertFalse(check.start_request(True, True, True, 0))

    def test_same_typo_twice_can_pass_manual_comparison(self):
        for entered, reference in ((0x0A42, 0x0A43), (0x0A43, 0x0A42), (0x0A43, 0x0A43)):
            check = self.preflight({0: 0x0A42})
            loader = Loader()
            loader.tick()
            for a in range(256):
                word = entered if a == 0 else 0xFF00
                self.press(check, word)
                self.assertTrue(check.verify(a, word, written=True, settled=True))
            for digit in f"{reference:04X}":
                loader.tick(key=int(digit, 16))
                self.assertEqual(loader.tick()["pwe_n"], 1)
            self.assertFalse(self.compare(check, 0, entered, None, settled=True))
            matched = self.compare(check, 0, entered, loader.ld, settled=True)
            self.assertEqual(matched, entered == reference)
            if matched:
                self.assertNotEqual(entered, check.image[0])
                for a in range(1, 256):
                    self.assertTrue(self.compare(check, a, 0xFF00, 0xFF00, settled=True))
                self.assertTrue(check.complete)
            else:
                self.assertFalse(check.release())

    def test_correct_only_ld_on_read_keeps_progress_and_never_writes(self):
        card, check = self.run_reload()
        before = tuple(card.words)
        loader = Loader()
        loader.tick()
        for a, expected in enumerate(check.image):
            read = card.cycle(la=a)
            self.assertFalse(self.compare(check, a, read["ir"], expected ^ 1, settled=True))
            self.assertFalse(check.release())
            for digit in f"{expected:04X}":
                for key in (int(digit, 16), None):
                    n = loader.tick(key=key)
                    self.assertEqual((n["loe_n"], n["pwe_n"]), (1, 1))
                    read = card.cycle(la=a, loe_n=n["loe_n"], pwe_n=n["pwe_n"])
                    self.assertEqual((read["WE_n"], read["ram_drive"]), (1, True))
            for b, ld, stable, confirmed in ((a^1, expected, True, True),
                                            (a, None, True, True), (a, expected, False, True),
                                            (a, expected, True, False), (a, expected^1, True, True)):
                self.assertFalse(self.compare(check, b, read["ir"], ld,
                                                   settled=stable, confirmed=confirmed))
            self.assertTrue(check.failed)
            self.assertEqual(check.final_checked, a)
            self.assertTrue(self.compare(check, a, read["ir"], loader.ld,
                                              settled=True, confirmed=True))
            self.assertEqual(check.final_checked, a+1)
            self.assertFalse(self.compare(check, a, read["ir"], loader.ld,
                                               settled=True, confirmed=True))
        self.assertEqual(tuple(card.words), before)
        self.assertTrue(check.release())

    def test_repair_only_failed_address_then_restart_final_read(self):
        card, check = self.run_reload()
        card.words[255] ^= 1
        for a in range(256):
            self.assertEqual(self.compare(check, a, card.words[a], check.image[a], settled=True),
                             a != 255)
        self.assertTrue(check.failed)
        self.assertFalse(check.release())
        for address, allowed, confirmed in ((0, True, True), (255, False, True),
                                             (255, True, False)):
            for pressed in (False, True):
                self.assertIsNone(check.repair_key(pressed, address, 0xFF00,
                                                   allowed=allowed, confirmed=confirmed))
        def repair():
            for pressed in (False, True):
                value = check.repair_key(pressed, 255, 0xFF00, allowed=True, confirmed=True)
                self.assertEqual(value, 0xFF00 if pressed else None)

        for a, written, settled, word in ((0, True, True, 0xFF00), (255, False, True, 0xFF00),
                                         (255, True, False, 0xFF00), (255, True, True, 0xFF01)):
            repair()
            self.assertFalse(self.compare(check, 255, 0xFF00, 0xFF00, settled=True, confirmed=True))
            self.assertFalse(check.verify(a, word, written=written, settled=settled))
            self.assertFalse(self.compare(check, 255, 0xFF00, 0xFF00, settled=True, confirmed=True))
            self.assertFalse(check.release())
        repair()
        card.cycle(la=255, data=0xFF00, loe_n=0)
        write = card.cycle(la=255, data=0xFF00, loe_n=0, pwe_n=0)
        card.cycle(la=255, data=0xFF00, loe_n=0)
        read = card.cycle(la=255)
        self.assertTrue(check.verify(255, read["ir"], written=write["WE_n"] == 0,
                                     settled=read["ram_drive"]))
        self.assertFalse(check.failed)
        self.assertEqual(check.final_checked, 0)
        self.assertFalse(self.compare(check, 255, 0xFF00, 0xFF00, settled=True))
        for a in range(256):
            self.assertFalse(check.release())
            self.assertTrue(self.compare(check, a, card.words[a], check.image[a], settled=True))
        self.assertTrue(check.release())

    def test_alias_can_escape_immediate_readback(self):
        for bit in range(8):
            mask = 1 << bit
            card, check = self.run_reload(mask)
            # 同じ故障を残したまま、登録後に別途先頭から照合する。
            final = [card.cycle(la=a & ~mask)["ir"] for a in range(256)]
            self.assertEqual(final[0], check.image[mask])
            self.assertNotEqual(final[0], check.image[0])
            self.assertFalse(self.compare(check, 0, final[0], check.image[0], settled=True))
            self.assertTrue(check.failed)
            self.assertFalse(check.release())

    def test_equal_words_can_hide_stuck_la0_even_in_final_pass(self):
        # 00 は HLT、残りは全て同値。試験用 SRAM の初期値は 0000。
        # 故障が事前検査の後に発生した場合、同値の最終照合には限界がある。
        check, card = self.preflight({0: 0xFF00}), ProgramCard()
        card.cycle()
        for address in range(256):
            self.press(check, 0xFF00)
            la = address & ~1
            card.cycle(la=la, data=0xFF00, loe_n=0)
            write = card.cycle(la=la, data=0xFF00, loe_n=0, pwe_n=0)
            card.cycle(la=la, data=0xFF00, loe_n=0)
            read = card.cycle(la=la)
            self.assertTrue(check.verify(address, read["ir"],
                                         written=write["WE_n"] == 0,
                                         settled=read["ram_drive"]))
        for address in range(256):
            read = card.cycle(la=address & ~1)
            self.assertTrue(self.compare(check, address, read["ir"], 0xFF00, settled=read["ram_drive"]))
        self.assertTrue(check.complete)
        self.assertEqual(card.cycle(pc=1, run=1)["ir"], 0x0000)
        self.assertNotEqual(card.words[1], check.image[1])

    def test_pc_card_clears_every_previous_address(self):
        pc = Card("pc")
        for address in range(256):
            pins = {f"IR{i}": address >> i & 1 for i in range(8)}

            def drive(ck, rst_n):
                n = pc.eval(dict(pins, PCK=ck, PC_EN=0, PC_LD_n=0, RST_n=rst_n))
                return sum(n[f"PC{i}"] << i for i in range(8))

            drive(0, 1)
            self.assertEqual(drive(1, 1), address)
            self.assertEqual(drive(1, 0), 0)
            self.assertEqual(drive(1, 1), 0)

    def test_release_requires_new_stop_run_and_read(self):
        gate, clock = Restart(), ClockCard()
        clock.eval(reset=1)
        # 解除前の STOP は使わない。解除後に RUN が残っても開始しない。
        for locked, switch, ready, run, t0_n in (
                (1,0,1,0,0), (1,1,1,0,0), (0,1,1,0,0), (0,1,1,0,0),
                (0,0,1,0,0), (0,1,0,0,0), (0,1,1,1,0), (0,1,1,1,1)):
            request = gate.sample(locked, switch, ready)
            clock.eval(run_sw=request)
            n = clock.eval(step=1, run_sw=request)
            self.assertEqual((n["RUN"], n["T0_n"]), (run, t0_n))
        self.assertFalse(gate.sample(1, 0, 1))
        self.assertFalse(gate.sample(0, 1, 1))
