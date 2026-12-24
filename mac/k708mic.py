# Copyright © 2026 Mo3ty. All rights reserved.
"""Writes the computer's sound to stdout as k708audio expects it: 16-bit mono at audio.RATE.

macOS doesn't let apps record its own output simply, so this uses a loopback device (BlackHole, Loopback) if there
is one, otherwise the default microphone.
"""
import array, sys
import k708audio as audio

LOOPBACK = "blackhole", "loopback", "soundflower"


class Resampler:
    """Averages neighbouring samples down to audio.RATE."""
    def __init__(self, rate):
        self.step, self.at, self.total, self.count = rate / audio.RATE, rate / audio.RATE, 0, 0

    def feed(self, samples):
        out = array.array("h")
        for s in samples:
            self.total += s
            self.count += 1
            self.at -= 1
            if self.at <= 0:
                out.append(round(self.total / self.count))
                self.total, self.count = 0, 0
                self.at += self.step
        return out.tobytes()


def main():
    import sounddevice as sd
    device = next((i for i, d in enumerate(sd.query_devices())
                   if d["max_input_channels"] and any(n in d["name"].lower() for n in LOOPBACK)), None)
    rate = int(sd.query_devices(device, "input")["default_samplerate"])
    down = Resampler(rate)
    with sd.RawInputStream(samplerate=rate, device=device, channels=1, dtype="int16", blocksize=rate // 25) as s:
        while True:
            sys.stdout.buffer.write(down.feed(array.array("h", bytes(s.read(rate // 25)[0]))))
            sys.stdout.buffer.flush()
