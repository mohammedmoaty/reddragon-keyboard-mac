# Copyright © 2026 Mo3ty. All rights reserved.
"""Runs the Mac window against a pretend keyboard. SHOTS=folder also saves a picture of every page."""
import os, select, socket, sys, tempfile, time, unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import k708_mac as g
from PIL import Image
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
import test_k708screen as fake
k, scr, usb, kmap = g.k, g.scr, g.usb, g.kmap
IDENT = dict(maker="REDRAGON", product="Gaming KB", id="320f:511b", firmware="2.06", receiver="1.05")
SHOTS = os.environ.get("SHOTS")
SHIFT, H, SPACE = Qt.Key.Key_Shift, Qt.Key.Key_H, Qt.Key.Key_Space


class Dev:
    """The part of hid.device that k708hid uses, over a socket."""
    def __init__(self, sock): self.s, self.wait = sock, False
    def write(self, d): return self.s.send(d)
    def read(self, n, ms=0): return list(self.s.recv(n)) if select.select([self.s], [], [], ms / 1000)[0] else []


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app = g.application()

    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)
        k.BACKUP_DIR = self.d / "b"; g.i18n.FILE = self.d / "s.json"; g.i18n.lang = "ar"; g.direction()
        a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM if g.MAC else socket.SOCK_SEQPACKET); self.a = a
        self.f = fake.FakeScreen(b); self.f.mem[0x19] = 0; self.f.mem[1:9] = bytes.fromhex("010504000000ffff"); self.f.start()
        def with_keyboard(fn):
            with usb.LOCK: return fn(usb.Keyboard(Dev(a)))
        usb.with_keyboard, usb.identity, g.board.battery = with_keyboard, lambda: IDENT, lambda kb: (100, True)

    def until(self, what, sec=10):
        end = time.monotonic() + sec
        while not what():
            self.assertLess(time.monotonic(), end, "timed out"); self.app.processEvents(); time.sleep(.003)

    def window(self):
        w = g.Window(); self.app.window = w; w.show(); self.idle(w); return w

    def idle(self, w): self.until(w.refresh.isEnabled); self.assertFalse(w.banner.isVisible(), w.banner.text())

    def test_mac_key_codes(self):
        # Carbon kVK_* numbers from Apple's HIToolbox/Events.h, checked by hand
        for vk, name in {0: "A", 1: "S", 3: "F", 5: "G", 4: "H", 6: "Z", 9: "V", 0x0B: "B", 0x0C: "Q", 0x0F: "R", 0x10: "Y", 0x11: "T", 0x12: "1",
                         0x16: "6", 0x17: "5", 0x18: "=", 0x1B: "-", 0x1D: "0", 0x1E: "]", 0x20: "U", 0x21: "[", 0x23: "P", 0x25: "L", 0x27: "'",
                         0x28: "K", 0x29: ";", 0x2A: "\\", 0x2B: ",", 0x2C: "/", 0x2D: "N", 0x2E: "M", 0x2F: ".", 0x32: "`"}.items():
            self.assertEqual(kmap.EVDEV[g.MAC_KEYS[vk]], (0x0A, kmap.HID[name]), name)
        self.assertEqual({c for n in g.MAC_KEYS.values() for c in [kmap.EVDEV[n][1]]} >= set(range(4, 0x32)), True)
        ev = lambda key, vk: QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, 0, vk, 0)
        self.assertEqual([kmap.EVDEV.get(g.evdev_code(ev(q, v), True)) for q, v in
                          ((Qt.Key.Key_Control, 0), (Qt.Key.Key_Meta, 0), (Qt.Key.Key_A, 0), (Qt.Key.Key_CapsLock, 0))],
                         [(9, 8), (9, 1), (0x0A, 4), None])

    def test_resampler(self):
        import array, math, k708mic
        for rate in (44100, 48000):
            r = k708mic.Resampler(rate); x = array.array("h", (round(9000 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(rate)))
            out = array.array("h", b"".join(r.feed(x[i:i + 1000]) for i in range(0, rate, 1000)))
            self.assertAlmostEqual(len(out), g.audio.RATE, delta=2)
            self.assertAlmostEqual(sum((a < 0) != (b < 0) for a, b in zip(out, out[1:])), 880, delta=4)

    def test_rejected_and_silent(self):
        self.f.fail_at = 0
        with self.assertRaises(k.KbError): scr.query(usb.Keyboard(Dev(self.a)), scr.SCREEN_DATA, 0, data=b"x")
        class Quiet(Dev):
            def read(self, n, ms=0): time.sleep(ms / 1000); return []
        kb = usb.Keyboard(Quiet(self.a)); kb.timeout = .05
        with self.assertRaisesRegex(k.KbError, "no reply"): kb.profile()

    def test_errors_are_explained(self):
        def no(e):
            def f(fn): raise e
            return f
        for e, text in ((PermissionError("x"), "e_perm"), (k.KbError("K708 not found"), "e_missing")):
            usb.with_keyboard = no(e); w = g.Window(); w.show(); self.until(w.refresh.isEnabled)
            self.assertEqual(w.banner.text(), g.t(text)); self.assertFalse(w.form.isEnabled())
            if SHOTS: w.grab().save(f"{SHOTS}/{text}.png")

    def test_screen(self):
        w = self.window(); self.assertEqual(w.info.text(), g.t("not_known")); self.assertFalse(w.upload_btn.isEnabled())
        fr = [Image.effect_noise((300, 200), 90).convert("RGB") for _ in range(4)]
        fr[0].save(self.d / "x.gif", save_all=True, append_images=fr[1:], duration=120)
        w.path = str(self.d / "x.gif"); w.prepare(); self.until(lambda: w.frames)
        self.assertEqual((len(w.frames), w.interval), (4, 120)); self.assertTrue(w.upload_btn.isEnabled())
        w.upload_btn.click(); self.assertFalse(w.close()); self.until(lambda: not w.uploading); self.idle(w)
        self.assertEqual(bytes(self.f.flash), b"".join(scr.encode(f, g.SCREEN) for f in w.frames))
        w2 = self.window(); self.assertEqual((w2.info.text(), len(w2.images)), (g.t("on_keyboard"), 4)); self.assertFalse(w2.upload_btn.isEnabled())
        self.f.fail_at = 112; w.upload(); self.until(lambda: not w.uploading); self.assertTrue(w.banner.isVisible())
        (self.d / "bad.png").write_text("no"); w.path = str(self.d / "bad.png"); w.prepare(); self.until(lambda: not w.frames)
        self.assertIn("تعذّر", w.info.text())

    def test_light_colors_keys_profile(self):
        w = self.window()
        w.mode.setCurrentIndex(1); w.color.set(b"\x12\xab\x7f"); w.bright.set(3); w.apply(); self.idle(w)
        self.assertEqual((self.f.mem[1], self.f.mem[2], bytes(self.f.mem[6:9])), (2, 3, b"\x12\xab\x7f"))
        w.undo(); self.idle(w); self.assertEqual(self.f.mem[1:9].hex(), "010504000000ffff")
        w.stack.setCurrentIndex(2); self.app.processEvents()
        u, x, y = w.painter.geometry_(); w.brush.set(b"\1\2\3")
        QTest.mouseClick(w.painter, Qt.MouseButton.LeftButton, pos=QPoint(int(x + u / 2), int(y + u / 2))); w.apply_colors(); self.idle(w)
        self.assertEqual((bytes(self.f.colors[:3]), self.f.mem[1]), (b"\1\2\3", 19))
        w.swap.setChecked(False); w.rate.setCurrentIndex(2); w.apply_keys(); self.idle(w)
        self.assertEqual((self.f.mem[0x13], self.f.mem[0x16]), (0, 2))
        w.sync(); self.idle(w); self.assertEqual(self.f.mem[0x29], 0x26 if time.localtime().tm_year == 2026 else self.f.mem[0x29])
        w.profiles.button(1).click(); self.idle(w); self.until(lambda: w.first[0] == 1); self.assertEqual(self.f.mem[0], 1)

    def test_remap_and_macro(self):
        w = self.window(); w.nav.button(3).click(); self.app.processEvents()
        u, x, y = w.picker.geometry_(); led, _, kx, ky, _ = next(r for r in g.keys.KEYS if r[1] == "A")
        QTest.mouseClick(w.picker, Qt.MouseButton.LeftButton, pos=QPoint(int(x + (kx + .5) * u), int(y + (ky + .5) * u)))
        self.assertEqual(w.picker.selected, led)
        w.kind.setCurrentIndex(1); w.key.setCurrentText("C"); w.mods[1].setChecked(True); w.apply_map(); self.idle(w)
        self.assertEqual(self.f.maps[led * 3:led * 3 + 3].hex(), "200106")
        w.kind.setCurrentIndex(2); w.media.setCurrentIndex(5); self.assertEqual(w.code_of(led, w.map).hex(), "30e900")
        w.reset_map(); w.apply_map(); self.idle(w); self.assertEqual(self.f.maps[:384], self.f.default)
        w.nav.button(4).click(); w.macro_name.setText("تحية"); w.toggle_record()
        for key, code, vk, kind in ((SHIFT, 42, 0, 6), (H, 35, 4, 6), (H, 35, 4, 7), (SHIFT, 42, 0, 7), (SPACE, 57, 0x31, 6), (SPACE, 57, 0x31, 7)):
            self.app.sendEvent(w.record_btn, QKeyEvent(QEvent.Type(kind), key, Qt.KeyboardModifier.NoModifier, code + 8, vk, 0))
        w.toggle_record(); self.idle(w)
        self.assertEqual([e[1:] for e in kmap.unpack_macros(self.f.macros)[0]], [(0x89, 2), (0x8A, 11), (0x0A, 11), (9, 2), (0x8A, 44), (0x0A, 44)])
        self.assertEqual(w.macro.itemText(0), "تحية"); w.delete_macro(0); self.idle(w); self.assertFalse(any(w.macros))

    def test_sound(self):
        g.MIC = [sys.executable, "-c", "import sys,random\nwhile 1: sys.stdout.buffer.write(random.randbytes(1024))"]
        w = self.window(); before = bytes(self.f.mem[1:9]); w.audio_on.setChecked(True)
        self.until(lambda: any(self.f.live)); self.assertEqual(self.f.mem[1], 21); w.audio_on.setChecked(False)
        self.assertEqual((bytes(self.f.mem[1:9]), w.audio), (before, None))

    def test_languages(self):
        w = self.window()
        for code in ("en", "ar"):
            w.switch(code); w = self.app.window; self.idle(w)
            self.assertEqual((g.i18n.lang, w.layoutDirection() == Qt.LayoutDirection.RightToLeft), (code, code == "ar"))
            self.assertEqual((w.footer.x(), w.footer.width(), w.footer.geometry().bottom()), (0, w.width(), w.height() - 1))
            for i, name in enumerate(g.PAGES):
                w.nav.button(i).click(); self.app.processEvents(); self.assertEqual(w.title.text(), g.t(name))
                page = w.stack.currentWidget()
                self.assertLessEqual(page.widget().minimumSizeHint().width(), page.viewport().width(), name)
                if SHOTS: w.grab().save(f"{SHOTS}/{code}-{i}-{name}.png")


if __name__ == "__main__":
    unittest.main()
