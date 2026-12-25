# RedDragon Keyboard – Redragon K708 Keyboard Software for Mac

Controls the Redragon K708 (USB cable): screen pictures and GIFs, lighting, key colors, key functions, macros, profiles and the clock. Arabic and English. macOS 12 or later, Intel and Apple chips.

**Install:**

1. Download `RedDragon-Keyboard-Mac.zip` from Releases, open it and drag RedDragon Keyboard to Applications.
2. Open the app. It is not signed by Apple, so the first time allow it in System Settings › Privacy & Security › Open Anyway. If macOS says the app is damaged, run this in Terminal:

       xattr -dr com.apple.quarantine "/Applications/RedDragon Keyboard.app"

3. Connect the keyboard with its cable.
4. If macOS asks for Input Monitoring, allow it, then close and reopen the app.
5. Lighting that follows sound asks for the microphone permission.

**Develop:** `mac/k708_mac.py` is the window (Qt), `mac/k708hid.py` the keyboard link, `mac/k708mic.py` the sound input; the `k708*.py` files in the main folder are the same as in the Linux version.
- Test: `cd mac && PYTHONPATH=..:. python test_k708_mac.py` (needs PySide6-Essentials 6.8.3, hidapi, Pillow).
- Build on Linux: `mac/build.py DOWNLOADS OUT` (also needs ziglang). DOWNLOADS holds:
  - both `cpython-3.12*-apple-darwin-install_only_stripped.tar.gz` (astral-sh/python-build-standalone)
  - macOS wheels: PySide6-Essentials and shiboken6 6.8.3, sounddevice; in `arm64/` and `x86_64/`: Pillow, hidapi, cffi
  - `tools/` with rcodesign (indygreg/apple-platform-rs); optional `on-keyboard.png`, the picture shown on first start
- Zip with `zip -ry`.

© 2026 All rights reserved By Mo3ty. Not made by Redragon.
