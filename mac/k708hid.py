# Copyright © 2026 Mo3ty. All rights reserved.
"""The keyboard through hidapi, so the shared k708*.py files work on macOS (and on Linux, for testing).

Importing this replaces the two Linux-only parts: k.Keyboard.query and scr.query, which use /dev/hidraw.
"""
import ctypes, sys, threading, time
import k708ctl as k
import k708screen as scr

MAC = sys.platform == "darwin"
if MAC:
    import hid
    _lib = ctypes.CDLL(hid.__file__)
    _lib.hid_init()
    _lib.hid_darwin_set_open_exclusive(0)               # share it: the system keeps typing with this keyboard
else:
    import hidraw as hid

USAGE = 0xFF1C, 0x92                                    # the vendor collection that takes the commands
RECEIVER = 0x511C
LOCK = threading.Lock()                                 # one conversation with the keyboard at a time


def ask_permission():
    """macOS lets an app open a keyboard only with "Input Monitoring"; this shows its question once."""
    if MAC:
        iokit = ctypes.CDLL("/System/Library/Frameworks/IOKit.framework/IOKit")
        iokit.IOHIDRequestAccess.restype = ctypes.c_bool
        iokit.IOHIDRequestAccess(ctypes.c_uint32(1))    # kIOHIDRequestTypeListenEvent


def find():
    for d in hid.enumerate(k.VID, k.PID):
        if (d["usage_page"], d["usage"]) == USAGE:
            return d
    raise k.KbError("K708 not found")


def exchange(dev, raw, timeout, status_ok):
    """Send one packet and wait for its reply. Key presses share this interface, so skip whatever isn't it."""
    while dev.read(k.SIZE):                             # drop stale input (the device is non-blocking)
        pass
    if dev.write(raw) < 0:
        raise k.KbError("writing to the keyboard failed")
    end = time.monotonic() + timeout
    while (left := end - time.monotonic()) > 0:
        r = bytes(dev.read(k.SIZE, max(1, int(left * 1000))))
        if len(r) != k.SIZE or r[0] != k.REPORT or r[3] != raw[3]:
            continue
        if not status_ok(r[7]):
            raise k.KbError(f"keyboard rejected command {raw[3]:#x} (status {r[7]:#x})")
        if r[5:7] == raw[5:7]:
            return r[8:8 + r[4]]
    raise k.KbError(f"no reply to command {raw[3]:#x}")


class Keyboard(k.Keyboard):
    def query(self, cmd, offset=0, length=0, data=b""):
        return exchange(self.fd, k.packet(cmd, offset, length, data), self.timeout, lambda s: s == 0)


def screen_query(kb, cmd, offset=0, length=0, data=b"", timeout=2.0):
    # byte 7 is the top of the offset for these commands; only FE and FF are errors
    return exchange(kb.fd, scr.raw_packet(cmd, offset, length, data), timeout, lambda s: s not in (0xFE, 0xFF))


scr.query = screen_query


def with_keyboard(fn):
    with LOCK:
        path, dev = find()["path"], hid.device()
        try:
            dev.open_path(path)
        except OSError as e:
            raise PermissionError(str(e))               # it is connected, but the system said no
        try:
            dev.set_nonblocking(1)
            return fn(Keyboard(dev))
        finally:
            dev.close()


def identity():
    """From the USB descriptors; nothing is sent to the keyboard."""
    version = lambda d: f"{d['release_number'] >> 8:x}.{d['release_number'] & 0xFF:02x}"
    d, receiver = find(), hid.enumerate(k.VID, RECEIVER)
    return {"maker": d["manufacturer_string"] or "", "product": d["product_string"] or "",
            "id": f"{k.VID:04x}:{k.PID:04x}", "firmware": version(d),
            "receiver": version(receiver[0]) if receiver else None}
