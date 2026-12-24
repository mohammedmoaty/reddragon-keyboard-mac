#!/usr/bin/env python3
# Copyright © 2026 Mo3ty. All rights reserved.
"""The K708 window for macOS, made with Qt. The keyboard code, texts and key map are the same files as on Linux."""
import json, os, shutil, sys, threading, time
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]            # in the app all files are in one folder; here the shared ones are above
import k708ctl as k
import k708_i18n as i18n

MAC = sys.platform == "darwin"
if MAC:
    k.BACKUP_DIR = Path.home() / "Library/Application Support/K708"
    i18n.FILE = k.BACKUP_DIR / "settings.json"
import k708board as board
import k708keys as keys
import k708map as kmap
import k708audio as audio
import k708screen as scr
import k708hid as usb
from k708_i18n import t
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QColorDialog, QComboBox, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
                               QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

i18n.T.update({
    "e_perm": ("macOS is blocking the keyboard. Open System Settings › Privacy & Security › Input Monitoring, turn on RedDragon Keyboard, "
               "then reopen the app.",
               "يمنع نظام macOS الوصول إلى لوحة المفاتيح. افتح إعدادات النظام ‹ الخصوصية والأمن ‹ مراقبة الإدخال، وفعّل RedDragon Keyboard، ثم أعد فتح البرنامج."),
    "wired": ("USB cable", "كابل USB"),
    "audio_sub": ("Listens through the microphone, or through BlackHole if it is installed. Your lighting comes back afterwards.",
                  "يستمع عبر الميكروفون، أو عبر BlackHole إن كان مثبتًا، ثم تعود إضاءتك السابقة عند إيقافه"),
    "winlock": ("Lock the Windows (Command) key", "قفل مفتاح Windows (Command)"),
    "media_note": ("Volume and playback work on a Mac; the app shortcuts are mostly for Windows",
                   "الصوت والتشغيل يعملان على الماك، أما اختصارات البرامج فمعظمها مخصص لنظام Windows"),
})
MODES = list(k.MODES)
FITS = ["cover", "contain", "stretch"]
PAGES = ["screen", "light", "colors", "remap", "macros", "keys", "about"]
KINDS = ["original", "key", "media", "macro", "nothing"]
SCREEN = scr.Screen(240, 135, scr.APP_MAX_FRAMES)
ASSETS = next(p for p in (HERE / "assets", HERE.parent / "assets") if p.is_dir())
COPYRIGHT = "© 2026 All rights reserved By Mo3ty"
MIC = [os.environ["K708_EXE"], "--mic"] if "K708_EXE" in os.environ else [sys.executable, str(Path(__file__).resolve()), "--mic"]
CSS = """
* { color: #f5f5f7; font-size: 14px; }
QWidget#page, QScrollArea, QStackedWidget { background: transparent; border: none; }
QLabel { background: transparent; }
QLabel#title { font-size: 16px; font-weight: 700; }
QLabel#group { font-weight: 700; }
QLabel#soft { color: rgba(255,255,255,200); }
QLabel#small { color: rgba(255,255,255,180); font-size: 12px; }
QLabel#banner { background: #7a1119; padding: 10px 16px; border-radius: 10px; }
QLabel#toast { background: #34343c; border: 1px solid rgba(255,255,255,50); border-radius: 18px; padding: 9px 20px; }
QFrame#side { background: rgba(0,0,0,100); }
QLabel#footer { background: rgba(0,0,0,100); border-top: 1px solid rgba(255,255,255,26); color: rgba(255,255,255,180); font-size: 12px; padding: 9px; }
QFrame#card { background: rgba(24,24,30,215); border: 1px solid rgba(255,255,255,30); border-radius: 14px; }
QFrame#line { background: rgba(255,255,255,22); border: none; max-height: 1px; min-height: 1px; }
QPushButton { background: rgba(255,255,255,24); border: 1px solid rgba(255,255,255,34); border-radius: 9px; padding: 6px 14px;
  min-height: 22px; max-height: 22px; }
QPushButton:hover { background: rgba(255,255,255,40); }
QPushButton:checked { background: rgba(255,255,255,80); }
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QSpinBox:focus { border: 1px solid #ff6b75; }
QPushButton:disabled { color: rgba(255,255,255,95); }
QPushButton#pill, QPushButton#main { border-radius: 21px; padding: 0 20px; min-height: 40px; max-height: 40px; font-weight: 700; }
QPushButton#main { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #e0202d,stop:1 #ac0d18); border-color: #ff5560; }
QPushButton#main:hover { background: #f02c39; }
QPushButton#main:disabled { background: #5a1017; border-color: #7a2028; }
QPushButton#nav { max-height: 44px; background: transparent; border: 1px solid transparent; border-radius: 12px; }
QPushButton#nav:hover { background: rgba(255,255,255,16); }
QPushButton#nav:checked { background: rgba(227,32,45,100); border-color: rgba(255,85,96,130); }
QPushButton#nav:focus { border-color: #ff6b75; }
QPushButton#flat { background: transparent; border-color: transparent; padding: 6px; }
QPushButton#flat:hover { background: rgba(255,255,255,30); }
QComboBox, QLineEdit, QSpinBox { background: rgba(255,255,255,22); border: 1px solid rgba(255,255,255,34); border-radius: 9px;
  padding: 5px 10px; min-height: 22px; selection-background-color: #b00d18; }
QComboBox { combobox-popup: 0; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: url("ICONS/down.svg"); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: #1d1d23; border: 1px solid #4a4a52; selection-background-color: #b00d18; outline: none; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; }
QSlider::groove:horizontal { height: 5px; border-radius: 2px; background: rgba(255,255,255,45); }
QSlider[rtl="false"]::sub-page:horizontal:!disabled, QSlider[rtl="true"]::add-page:horizontal:!disabled { background: #d3121f; border-radius: 2px; }
QSlider::handle:horizontal { width: 18px; height: 18px; margin: -7px 0; border-radius: 9px; background: #f5f5f7; }
QSlider::handle:horizontal:focus { background: #ffb3b8; }
QProgressBar { background: rgba(255,255,255,30); border: none; border-radius: 8px; height: 18px; text-align: center; font-size: 12px; }
QProgressBar::chunk { background: #d3121f; border-radius: 8px; }
QScrollBar:vertical { background: transparent; width: 9px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,60); border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; }
QToolTip { background: #26262c; border: 1px solid #55555c; }
"""


class Later(QObject):
    """later(f) runs f on the window's thread."""
    ask = Signal(object)

    def __init__(self):
        super().__init__()
        self.ask.connect(self.answer, Qt.ConnectionType.QueuedConnection)

    def answer(self, f):
        f()

    def __call__(self, f):
        self.ask.emit(f)


def message(e):
    if isinstance(e, PermissionError):
        return t("e_perm")
    return t("e_missing") if "not found" in str(e) else t("e_other", e)


def macro_names_file():
    return i18n.FILE.with_name("macros.json")


# ---- small widgets ----
def label(text, kind="soft", center=True):
    w = QLabel(text, objectName=kind, wordWrap=True, textFormat=Qt.TextFormat.PlainText)
    if center:
        w.setAlignment(Qt.AlignmentFlag.AlignCenter)
    elif i18n.lang == "ar":                             # English values too, which Qt would put on the left
        w.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
    return w


def box(kind, *children, spacing=14, margins=(0, 0, 0, 0)):
    w = QWidget(objectName="page")
    lay = kind(w)
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for c in children:
        lay.addWidget(c)
    return w


def side_by_side(*children, spacing=14):
    w = box(QHBoxLayout, *children, spacing=spacing)
    for i in range(len(children)):
        w.layout().setStretch(i, 1)
        w.layout().setAlignment(children[i], Qt.AlignmentFlag.AlignTop)
    return w


def column(*children):
    w = box(QVBoxLayout, *children, margins=(20, 8, 20, 18))
    w.layout().addStretch(1)
    return w


def button(text, action, kind="", tip=""):
    b = QPushButton(text, objectName=kind, toolTip=tip)
    b.clicked.connect(lambda *_: action())
    return b


def pill(text, action, main=False, tip=""):
    return button(text, action, "main" if main else "pill", tip)


class Row(QWidget):
    def __init__(self, title, *widgets, subtitle="", wide=False):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 9, 16, 9)
        self.title, self.sub = label(title, "", False), label(subtitle, "small", False)
        self.sub.setVisible(bool(subtitle))
        text = box(QVBoxLayout, self.title, self.sub, spacing=2)
        lay.addWidget(text, 1)
        for w in widgets:
            w.setAccessibleName(title)
            lay.addWidget(w, 2 if wide else 0)
        self.setMinimumHeight(52)


class Card(QFrame):
    def __init__(self, *rows):
        super().__init__(objectName="card")
        self.rows, lay = rows, QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(0)
        self.lines = []
        for r in rows:
            self.lines.append(QFrame(objectName="line"))
            lay.addWidget(self.lines[-1])
            lay.addWidget(r)
        self.tidy()

    def tidy(self):
        """A line above every visible row but the first."""
        first = True
        for line, row in zip(self.lines, self.rows):
            line.setVisible(not row.isHidden() and not first)
            first = first and row.isHidden()


def group(title, *rows):
    card = Card(*rows)
    return box(QVBoxLayout, label(title, "group", False), card, spacing=8) if title else card


def combo(items=(), width=190):
    c = QComboBox(maxVisibleItems=14, minimumWidth=width)
    c.addItems(list(items))
    return c


class Switch(QAbstractButton):
    def __init__(self, on=False):
        super().__init__(checkable=True, checked=on)
        self.setFixedSize(46, 26)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else .45)
        p.setPen(QPen(QColor("#ff9aa1" if self.hasFocus() else "#00000000"), 1.5))
        p.setBrush(QColor("#d3121f" if self.isChecked() else "#55555e"))
        p.drawRoundedRect(QRectF(1, 1, 44, 24), 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white"))
        right = self.isChecked() != (self.layoutDirection() == Qt.LayoutDirection.RightToLeft)
        p.drawEllipse(QRectF(24 if right else 4, 4, 18, 18))


class ColorButton(QPushButton):
    changed = Signal()

    def __init__(self, rgb=b"\xff\0\0"):
        super().__init__()
        self.setFixedSize(64, 30)
        self.rgb = rgb
        self.clicked.connect(self.pick)

    def pick(self):
        c = QColorDialog.getColor(QColor(*self.rgb), self.window())
        if c.isValid():
            self.set(bytes([c.red(), c.green(), c.blue()]))

    def set(self, rgb):
        self.rgb = bytes(rgb)
        self.update()
        self.changed.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else .4)
        p.setPen(QPen(QColor(255, 255, 255, 255 if self.hasFocus() else 120), 1.5))
        p.setBrush(QColor(*self.rgb))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)


class Slider(QWidget):
    def __init__(self, top):
        super().__init__()
        self.bar, number = QSlider(Qt.Orientation.Horizontal, maximum=top, pageStep=1, minimumWidth=130, minimumHeight=24), QLabel("0")
        self.bar.setProperty("rtl", "true" if i18n.lang == "ar" else "false")
        number.setMinimumWidth(14)
        self.bar.valueChanged.connect(lambda v: number.setText(str(v)))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(number)
        lay.addWidget(self.bar)

    def setAccessibleName(self, name):
        self.bar.setAccessibleName(name)

    def value(self):
        return self.bar.value()

    def set(self, v):
        self.bar.setValue(v)


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(480, 270)
        self.image = None

    def show_image(self, image):
        self.image = image
        self.update()

    def paintEvent(self, _):
        if self.image:
            p = QPainter(self)
            p.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
            shape = QPainterPath()
            shape.addRoundedRect(QRectF(self.rect()), 10, 10)
            p.setClipPath(shape)
            p.drawImage(self.rect(), self.image)


class KeyboardView(QWidget):
    """A drawing of the keyboard. Always left to right, like the real one."""
    def __init__(self):
        super().__init__()
        self.setMinimumSize(560, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def look(self, led, text):
        """-> (r, g, b) as 0..255, text, whether it is selected."""
        raise NotImplementedError

    def geometry_(self):
        w, h = self.width() - 16, self.height() - 16
        u = min(w / keys.WIDTH, h / keys.HEIGHT)
        return u, 8 + (w - u * keys.WIDTH) / 2, 8 + (h - u * keys.HEIGHT) / 2

    def key_at(self, pos):
        u, ox, oy = self.geometry_()
        x, y = (pos.x() - ox) / u, (pos.y() - oy) / u
        return next((led for led, _, kx, ky, w in keys.KEYS if kx <= x < kx + w and ky <= y < ky + 1), None)

    def paintEvent(self, _):
        u, ox, oy = self.geometry_()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setLayoutDirection(Qt.LayoutDirection.LeftToRight)       # keeps [ and ] from being mirrored
        font = QFont(self.font())
        font.setPixelSize(max(8, round(u * .27)))
        p.setFont(font)
        for led, text, x, y, width in keys.KEYS:
            (r, g, b), text, selected = self.look(led, text)
            area = QRectF(ox + x * u + 2, oy + y * u + 2, width * u - 4, u - 4)
            p.setPen(QPen(QColor(255, 255, 255, 255 if selected else 56), 2 if selected else 1))
            p.setBrush(QColor(r, g, b) if r + g + b else QColor(28, 28, 36))
            p.drawRoundedRect(area, u * .16, u * .16)
            p.setPen(QColor("black" if .3 * r + .59 * g + .11 * b > 115 else "white"))
            p.drawText(area, Qt.AlignmentFlag.AlignCenter, text)


class KeyPicker(KeyboardView):
    """Choose one key; changed ones are red."""
    def __init__(self, picked):
        super().__init__()
        self.selected, self.changed, self.picked = None, set(), picked

    def mousePressEvent(self, e):
        led = self.key_at(e.position())
        if led in kmap.EDITABLE:
            self.selected = led
            self.update()
            self.picked()

    def look(self, led, text):
        return (0xB3, 0x0D, 0x18) if led in self.changed else (0, 0, 0), text, led == self.selected


class KeyPainter(KeyboardView):
    """The keyboard, painted by clicking or dragging."""
    def __init__(self):
        super().__init__()
        self.colors, self.brush, self.dirty = bytearray(keys.SIZE), b"\xff\0\0", False

    def mousePressEvent(self, e):
        led = self.key_at(e.position())
        if led is not None:
            self.paint([led], b"\0\0\0" if e.buttons() & Qt.MouseButton.RightButton else self.brush)
    mouseMoveEvent = mousePressEvent                    # only comes while a button is down

    def paint(self, leds, rgb):
        for led in leds:
            self.colors[led * 3:led * 3 + 3] = rgb
        self.dirty = True
        self.update()

    def load(self, colors, dirty=False):
        self.colors, self.dirty = bytearray(colors), dirty
        self.update()

    def look(self, led, text):
        return tuple(self.colors[led * 3:led * 3 + 3]), text, False


# ---- recording keys ----
_EVDEV = {code: n for n, code in kmap.EVDEV.items()}
_ROWS = {0x00: "ASDFHGZXCV", 0x0B: "BQWERYT123465=97-80]OU[IP", 0x25: "LJ'K;\\,/NM."}
MAC_KEYS = {first + i: _EVDEV[0x0A, kmap.HID[c]] for first, row in _ROWS.items() for i, c in enumerate(row)}
MAC_KEYS.update({n: _EVDEV[0x0A, kmap.HID[c]] for n, c in {
    0x24: "Enter", 0x30: "Tab", 0x31: "Space", 0x32: "`", 0x33: "Backspace", 0x35: "Esc", 0x60: "F5", 0x61: "F6", 0x62: "F7",
    0x63: "F3", 0x64: "F8", 0x65: "F9", 0x67: "F11", 0x69: "Print Screen", 0x6D: "F10", 0x6F: "F12", 0x72: "Insert", 0x73: "Home",
    0x74: "Page Up", 0x75: "Delete", 0x76: "F4", 0x77: "End", 0x78: "F2", 0x79: "Page Down", 0x7A: "F1", 0x7B: "←", 0x7C: "→",
    0x7D: "↓", 0x7E: "↑"}.items()})
MAC_MODS = {Qt.Key.Key_Meta: 29, Qt.Key.Key_Control: 125, Qt.Key.Key_Shift: 42, Qt.Key.Key_Alt: 56}    # Qt calls Command "Control"


def evdev_code(event, mac=MAC):
    """The number k708map.Recorder expects. macOS key codes are positions, so any typing language works."""
    if not mac:
        return event.nativeScanCode() - 8
    # modifiers come without a key code, and 0 would mean A
    return MAC_MODS.get(event.key()) or (None if event.key() == Qt.Key.Key_CapsLock else MAC_KEYS.get(event.nativeVirtualKey()))


class Window(QWidget):
    def __init__(self, old=None):
        super().__init__()
        self.setWindowTitle(t("app"))
        self.resize(old.size() if old else QSize(1040, 740))
        self.setMinimumSize(900, 600)
        self.later = Later()
        self.first = old.first if old else None         # (profile, lighting) when the app opened
        self.path = old.path if old else None
        self.first_colors = old.first_colors if old else None
        self.audio, self.recorder, self.map = None, None, None
        self.uploading, self.frames, self.interval, self.filling = False, [], 100, False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.next_frame)

        self.title = label("", "title")
        self.refresh = QPushButton(objectName="flat", icon=self.icon("refresh"), iconSize=QSize(20, 20), toolTip=t("refresh"),
                                   accessibleName=t("refresh"))
        self.refresh.clicked.connect(lambda: self.load())
        gap = QWidget(objectName="page")
        gap.setFixedWidth(34)
        head = box(QHBoxLayout, self.refresh, self.title, gap, margins=(14, 10, 14, 4))
        head.layout().setStretch(1, 1)
        self.banner = label("", "banner", False)
        self.banner.hide()

        self.stack, self.nav = QStackedWidget(), QButtonGroup(self)
        nav = box(QVBoxLayout, spacing=4, margins=(12, 0, 12, 0))
        for i, name in enumerate(PAGES):
            scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame,
                                 horizontalScrollBarPolicy=Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.viewport().setAutoFillBackground(False)
            scroll.setWidget(getattr(self, name + "_page")())
            self.stack.addWidget(scroll)
            b = QPushButton(objectName="nav", checkable=True, accessibleName=t(name), minimumHeight=44)
            lay = QHBoxLayout(b)                        # a layout, so icon and text follow the reading direction
            lay.setContentsMargins(12, 0, 12, 0)
            lay.setSpacing(12)
            pic = QLabel(pixmap=self.icon(name).pixmap(QSize(18, 18), self.devicePixelRatioF()))
            for w, stretch in ((pic, 0), (label(t(name), "", False), 1)):
                w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                lay.addWidget(w, stretch)
            self.nav.addButton(b, i)
            nav.layout().addWidget(b)
        self.nav.idToggled.connect(lambda i, on: on and self.show_page(i))

        self.profiles, self.langs = QButtonGroup(self), QButtonGroup(self)
        self.profile_box = box(QHBoxLayout, spacing=4)
        for n in range(board.PROFILES):
            b = QPushButton(str(n + 1), checkable=True, toolTip=t("profile_now", n + 1), accessibleName=t("profile_now", n + 1))
            self.profiles.addButton(b, n)
            self.profile_box.layout().addWidget(b)
        self.profiles.idClicked.connect(self.choose_profile)
        self.lang_box = box(QHBoxLayout, spacing=4)
        for i, (code, name) in enumerate((("en", "English"), ("ar", "العربية"))):
            b = QPushButton(name, checkable=True, checked=i18n.lang == code)
            self.langs.addButton(b, i)
            self.lang_box.layout().addWidget(b)
        self.langs.idClicked.connect(lambda i: self.switch(("en", "ar")[i]))

        logo = QPixmap(str(ASSETS / "redragon-logo.png"))
        logo.setDevicePixelRatio(logo.width() / 124)
        mark = QLabel(pixmap=logo, alignment=Qt.AlignmentFlag.AlignCenter)
        side = QFrame(objectName="side")
        side.setFixedWidth(236)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(0, 22, 0, 14)
        lay.setSpacing(12)
        lay.addWidget(mark)
        lay.addWidget(nav)
        lay.addStretch(1)
        lay.addWidget(label(t("profile_pick"), "small"))
        for w in (self.profile_box, self.lang_box):
            w.layout().setContentsMargins(24, 0, 24, 0)
            lay.addWidget(w)
        self.banner_box = box(QVBoxLayout, self.banner, margins=(20, 0, 20, 0))
        view = box(QVBoxLayout, head, self.banner_box, self.stack, spacing=6)
        body = box(QHBoxLayout, side, view, spacing=0)
        body.layout().setStretch(1, 1)
        self.footer = label(COPYRIGHT, "footer")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(body, 1)
        lay.addWidget(self.footer)
        self.toast_label = label("", "toast")
        self.toast_label.setParent(self)
        self.toast_label.setWordWrap(False)
        self.toast_label.hide()
        self.toast_timer = QTimer(self, singleShot=True, interval=3000)
        self.toast_timer.timeout.connect(self.toast_label.hide)

        self.nav.button(old.nav.checkedId() if old else 0).setChecked(True)
        if old:
            self.fit.setCurrentIndex(old.fit.currentIndex())
            self.brush.set(old.brush.rgb)
            self.painter.load(old.painter.colors, old.painter.dirty)
        QApplication.instance().installEventFilter(self)
        self.prepare()
        self.load(keep_paint=True)

    # ---- window ----
    @staticmethod
    def icon(name):
        return QIcon(str(HERE / "icons" / f"{name}.svg"))

    def paintEvent(self, _):
        p, w, h = QPainter(self), self.width(), self.height()
        base = QLinearGradient(0, 0, w, h)
        base.setColorAt(0, QColor("#17171c"))
        base.setColorAt(1, QColor("#0a0a0d"))
        p.fillRect(self.rect(), base)
        x = w - 118 if self.layoutDirection() == Qt.LayoutDirection.RightToLeft else 118
        for cx, cy, size, c in ((x, 80, 420, QColor(255, 16, 32, 60)), (w - x, h, 560, QColor(255, 30, 50, 26))):
            glow = QRadialGradient(QPointF(cx, cy), size)
            glow.setColorAt(0, c)
            glow.setColorAt(1, QColor(0, 0, 0, 0))
            p.fillRect(self.rect(), glow)

    def show_page(self, i):
        self.stack.setCurrentIndex(i)
        self.title.setText(t(PAGES[i]))
        self.nav.button(i).setFocus()

    def switch(self, code):
        """Rebuild the window in the other language and reading direction."""
        if code == i18n.lang:
            return
        self.stop_audio()
        i18n.choose(code)
        direction()
        app = QApplication.instance()
        app.removeEventFilter(self)
        app.window = Window(self)
        app.window.move(self.pos())
        app.window.show()
        self.timer.stop()
        self.hide()
        self.deleteLater()

    def closeEvent(self, e):
        if self.uploading:
            self.toast(t("wait"))
            e.ignore()
        else:
            self.stop_audio()

    def toast(self, text):
        self.toast_label.setText(text)
        self.toast_label.adjustSize()
        self.toast_label.move((self.width() - self.toast_label.width()) // 2, self.height() - 100)
        self.toast_label.show()
        self.toast_label.raise_()
        self.toast_timer.start()

    def warn(self, text=""):
        self.banner.setText(text)
        self.banner.setVisible(bool(text))

    def busy(self, on):
        for w in (self.refresh, self.lang_box, self.profile_box):
            w.setEnabled(not on)
        for w in (self.form, self.colors_form, self.remap_form, self.macros_form, self.keys_form):
            w.setEnabled(not on and self.first is not None)
        self.upload_btn.setEnabled(not on and bool(self.frames))

    def run(self, work, done, always=lambda: None):
        """Talk to the keyboard off the window's thread."""
        self.busy(True)

        def finish(result, err):
            always()
            self.warn(message(err) if err else "")
            if not err:
                done(result)
            self.busy(False)

        def thread():
            try:
                result, err = usb.with_keyboard(work), None
            except Exception as e:                      # whatever it is, show it instead of freezing the window
                result, err = None, e
            self.later(lambda: finish(result, err))
        threading.Thread(target=thread, daemon=True).start()

    def load(self, keep_paint=False):
        def work(kb):
            p = kb.profile()
            try:
                screen = scr.screen(kb)
                shown = scr.current(kb, screen)
            except k.KbError:
                screen = shown = None
            return shown, p, kb.light(p), board.read_keys(kb), screen, usb.identity(), board.battery(kb), keys.read(kb), kmap.load(kb)

        def done(r):
            shown, p, light, settings, screen, ident, power, colors, loaded = r
            if self.first is None or self.first[0] != p:
                self.first, self.first_colors = (p, light), colors
            if not self.path:
                self.show_current(shown)
            if light[0] != audio.MODE:
                self.show_light(light)
            self.profiles.button(p).setChecked(True)
            self.show_map(loaded)
            if not (keep_paint and self.painter.dirty):
                self.painter.load(colors)
            self.show_keys(settings)
            self.show_info(p, settings, screen, ident, power)
        self.run(work, done)

    # ---- screen ----
    def screen_page(self):
        self.preview = Preview()
        frame = QFrame(objectName="card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.preview)
        self.info = label(t("pick_hint"))
        self.fit = combo((t(f) for f in FITS), 230)
        self.fit.currentIndexChanged.connect(self.prepare)
        self.upload_btn = pill(t("upload"), self.upload, main=True)
        self.upload_btn.setEnabled(False)
        self.bar = QProgressBar()
        self.bar.hide()
        self.page = column(frame, self.info, Card(Row(t("fit"), self.fit)),
                           side_by_side(pill(t("pick"), self.pick), self.upload_btn), self.bar, label(t("upload_note"), "small"))
        self.page.layout().setAlignment(frame, Qt.AlignmentFlag.AlignHCenter)
        return self.page

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, t("pick_title"), "", t("images") + " (*.png *.jpg *.jpeg *.gif *.webp *.bmp)")
        if path:
            self.path = path
            self.prepare()

    def prepare(self, *_):
        """Convert the chosen file and show exactly what the keyboard will get."""
        if not self.path:
            return
        path, fit = self.path, FITS[self.fit.currentIndex()]
        self.upload_btn.setEnabled(False)
        self.info.setText(t("preparing"))

        def done(frames, ms, err):
            if (path, fit) != (self.path, FITS[self.fit.currentIndex()]):
                return                                  # a newer choice is on its way
            self.frames, self.interval = frames, ms
            self.upload_btn.setEnabled(bool(frames) and self.refresh.isEnabled())
            if err:
                self.timer.stop()
                self.preview.show_image(None)
                self.info.setText(t("bad_file", err))
                return
            name = Path(path).name
            self.info.setText(t("frames", name, len(frames), ms) if len(frames) > 1 else name)
            self.play(frames, ms)

        def work():
            try:
                frames, ms = scr.load_frames(path, SCREEN, fit)
                err = None
            except Exception as e:
                frames, ms, err = [], 100, e
            self.later(lambda: done(frames, ms, err))
        threading.Thread(target=work, daemon=True).start()

    def show_current(self, shown):
        """The picture that is on the keyboard now."""
        if shown:
            self.play(*shown)
        self.info.setText(t("on_keyboard" if shown else "not_known"))

    def play(self, frames, ms):
        self.images = [QImage(f.tobytes(), f.width, f.height, f.width * 3, QImage.Format.Format_RGB888).copy() for f in frames]
        self.at = -1
        self.next_frame()
        self.timer.start(ms) if len(frames) > 1 else self.timer.stop()

    def next_frame(self):
        self.at = (self.at + 1) % len(self.images)
        self.preview.show_image(self.images[self.at])

    def upload(self):
        frames, ms, last = self.frames, self.interval, [-1]
        self.uploading = True
        self.page.setEnabled(False)
        self.bar.setValue(0)
        self.bar.show()

        def progress(done, total):                      # called from the worker thread
            pct = done * 100 // total
            if pct != last[0]:
                last[0] = pct
                self.later(lambda: self.bar.setValue(pct))

        def finished():
            self.uploading = False
            self.page.setEnabled(True)
            self.bar.hide()
        self.run(lambda kb: scr.upload(kb, frames, ms, progress),
                 lambda _: (self.info.setText(t("on_keyboard")), self.toast(t("uploaded"))), finished)

    # ---- profiles ----
    def choose_profile(self, n):
        self.stop_audio()
        self.run(lambda kb: board.choose_profile(kb, n), lambda _: (self.toast(t("profile_now", n + 1)), self.later(self.load)))

    # ---- lights with sound ----
    def toggle_audio(self, on):
        if on and not self.audio:
            self.audio = audio.AudioLight(usb.with_keyboard, lambda e: self.later(lambda: self.audio_failed(e)), MIC)
        elif not on:
            self.stop_audio()

    def stop_audio(self):
        running, self.audio = self.audio, None
        if running:
            running.stop()
            self.audio_on.setChecked(False)

    def audio_failed(self, e):
        self.audio = None
        self.audio_on.setChecked(False)
        self.warn(message(e))

    # ---- lighting ----
    def light_page(self):
        self.mode, self.color = combo((i18n.mode(n) for n in MODES), 150), ColorButton()
        color_row = Row(t("color"), self.color)
        self.random, self.reverse, self.audio_on = Switch(), Switch(), Switch()
        self.random.toggled.connect(lambda on: color_row.setEnabled(not on))
        self.bright, self.speed = Slider(k.MAX_BRIGHTNESS), Slider(5)
        self.audio_on.toggled.connect(self.toggle_audio)
        self.form = column(
            side_by_side(group(t("look"), Row(t("mode"), self.mode), color_row, Row(t("random"), self.random),
                               Row(t("brightness"), self.bright)),
                         group(t("motion"), Row(t("speed"), self.speed), Row(t("reverse"), self.reverse, subtitle=t("reverse_sub")))),
            side_by_side(pill(t("apply"), self.apply, main=True), pill(t("undo"), self.undo, tip=t("undo_tip"))),
            Card(Row(t("audio"), self.audio_on, subtitle=t("audio_sub"))))
        return self.form

    def show_light(self, d):
        self.mode.setCurrentIndex(next((i for i, n in enumerate(MODES) if k.MODES[n] == d[0]), 0))
        self.bright.set(d[1])
        self.speed.set(5 - min(d[2], 5))
        self.reverse.setChecked(d[3] == 1)
        self.random.setChecked(d[4] != 0)
        self.color.set(d[5:8])

    def choices(self):
        random = self.random.isChecked()
        return SimpleNamespace(mode=MODES[self.mode.currentIndex()], brightness=self.bright.value(), speed=self.speed.value(),
                               direction=int(self.reverse.isChecked()), random=random, color=None if random else self.color.rgb)

    def apply(self):
        self.stop_audio()
        want, first = self.choices(), self.first

        def work(kb):
            p = kb.profile()
            old = kb.light(p)
            new = k.apply(old, want)
            if new != old:
                f = k.BACKUP_DIR / f"gui-{time.strftime('%Y%m%d')}-p{first[0] + 1}-{first[1].hex()}.json"
                if not f.exists():
                    k.save(f, *first)
                kb.write_light(p, new)
            return new
        self.run(work, lambda d: (self.show_light(d), self.toast(t("applied"))))

    def undo(self):
        self.stop_audio()
        p, d = self.first
        self.run(lambda kb: kb.write_light(p, d, trusted=True), lambda _: (self.show_light(d), self.toast(t("undone"))))

    # ---- key colors ----
    def colors_page(self):
        self.painter, self.brush = KeyPainter(), ColorButton()
        self.brush.changed.connect(lambda: setattr(self.painter, "brush", self.brush.rgb))
        every = [key[0] for key in keys.KEYS]

        def quick(text, leds, off=False):
            return button(text, lambda: self.painter.paint(leds, b"\0\0\0" if off else self.painter.brush))
        self.colors_form = column(
            Card(self.painter), label(t("paint_hint")), Card(Row(t("paint_color"), self.brush)),
            side_by_side(quick(t("all"), every), quick("WASD", keys.WASD), quick(t("arrows"), keys.ARROWS),
                         quick(t("all_off"), every, off=True), spacing=10),
            side_by_side(pill(t("apply"), self.apply_colors, main=True),
                         pill(t("first_colors"), lambda: self.painter.load(self.first_colors, dirty=True), tip=t("first_colors_tip"))))
        return self.colors_form

    def apply_colors(self):
        self.stop_audio()
        want = bytes(self.painter.colors)

        def done(light):
            self.painter.dirty = False
            self.show_light(light)
            self.toast(t("applied"))
        self.run(lambda kb: keys.write(kb, want), done)

    # ---- key functions ----
    def remap_page(self):
        self.picker = KeyPicker(lambda: self.show_function())
        self.kind = combo(t(n) for n in KINDS)
        self.kind.setEnabled(False)
        self.kind.setMinimumWidth(240)
        self.kind_row = Row(t("pick_key"), self.kind)
        self.key, self.media, self.macro = combo(kmap.KEY_NAMES), combo((t(n) for n in kmap.MEDIA), 240), combo((), 240)
        self.mods = {bit: QPushButton({"Alt": "Alt ⌥", "Win": "Win ⌘"}.get(name, name), checkable=True) for name, bit in kmap.MODS.items()}
        self.times = QSpinBox(minimum=1, maximum=255, minimumWidth=70)
        rows = {"key": (Row(t("key_row"), self.key), Row(t("with"), *self.mods.values())),
                "media": (Row(t("media_row"), self.media, subtitle=t("media_note")),),
                "macro": (Row(t("macro"), self.macro), Row(t("times"), self.times))}
        for b in self.mods.values():
            b.setAccessibleName(b.text())
            b.toggled.connect(self.edit_function)
        self.times.valueChanged.connect(self.edit_function)
        for c in (self.kind, self.key, self.media, self.macro):
            c.currentIndexChanged.connect(self.edit_function)
        self.kind_rows = rows
        self.function_card = Card(self.kind_row, *(r for group_ in rows.values() for r in group_))
        self.remap_form = column(
            Card(self.picker), label(t("map_hint")), self.function_card,
            side_by_side(pill(t("apply"), self.apply_map, main=True), pill(t("map_reset"), self.reset_map, tip=t("map_reset_tip"))))
        self.show_rows()
        return self.remap_form

    def show_map(self, loaded):
        self.map, self.default_map = bytearray(loaded.map), loaded.default
        self.show_macros(loaded.macros)
        self.show_function()

    def code_of(self, led, table):
        return bytes(table[led * 3:led * 3 + 3])

    def show_rows(self):
        i = self.kind.currentIndex()
        kind = KINDS[i] if self.picker.selected is not None and i >= 0 else "original"
        for n, rows in self.kind_rows.items():
            for row in rows:
                row.setVisible(kind == n)
        self.function_card.tidy()

    def show_changed(self):
        self.picker.changed = {i for i in kmap.EDITABLE if self.code_of(i, self.map) != self.code_of(i, self.default_map)}
        self.picker.update()

    def show_function(self):
        """Fill the rows from the selected key."""
        led = self.picker.selected
        self.show_changed()
        if led is not None:
            self.filling = True
            name = next(key[1] for key in keys.KEYS if key[0] == led)
            self.kind.setEnabled(True)
            self.kind_row.title.setText(t("does", f"\u2068{name}\u2069"))
            kind, value = kmap.parse(self.code_of(led, self.map), self.code_of(led, self.default_map))
            self.kind.setCurrentIndex(KINDS.index(kind) if kind in KINDS else -1)
            name, mods = value if kind == "key" else ("—", 0)
            self.key.setCurrentIndex(kmap.KEY_NAMES.index(name))
            for bit, b in self.mods.items():
                b.setChecked(bool(mods & bit))
            self.media.setCurrentIndex(list(kmap.MEDIA).index(value) if kind == "media" else 0)
            slot, times = value if kind == "macro" else (0, 1)
            if slot < len(self.macros):
                self.macro.setCurrentIndex(slot)
            self.times.setValue(times)
            self.filling = False
        self.show_rows()

    def edit_function(self, *_):
        """The user changed a row: update the key."""
        led, i = self.picker.selected, self.kind.currentIndex()
        if self.filling or led is None or i < 0:
            return
        kind, code = KINDS[i], None
        if kind == "original":
            code = self.code_of(led, self.default_map)
        elif kind == "nothing":
            code = kmap.NOTHING
        elif kind == "media":
            code = list(kmap.MEDIA.values())[self.media.currentIndex()]
        elif kind == "macro" and any(self.macros):
            code = kmap.macro_code(self.macro.currentIndex(), self.times.value())
        elif kind == "macro":
            self.toast(t("no_macros"))
        elif kind == "key":
            code = kmap.key_code(kmap.KEY_NAMES[self.key.currentIndex()], sum(bit for bit, b in self.mods.items() if b.isChecked()))
            code = None if code == kmap.NOTHING else code       # nothing chosen yet
        if code:
            self.map[led * 3:led * 3 + 3] = code
            self.show_changed()
        self.show_rows()

    def reset_map(self):
        for led in kmap.EDITABLE:
            self.map[led * 3:led * 3 + 3] = self.code_of(led, self.default_map)
        self.show_function()

    def apply_map(self):
        want = bytes(self.map)
        self.run(lambda kb: kmap.write_map(kb, want), lambda _: self.toast(t("applied")))

    # ---- macros ----
    def macros_page(self):
        self.macros = []
        self.macro_name, self.timing = QLineEdit(maxLength=40, minimumWidth=240), Switch(True)
        self.record_btn = pill(t("record"), self.toggle_record, main=True)
        self.macro_list = box(QVBoxLayout)
        self.macros_form = column(label(t("macro_hint")),
                                  group(t("new_macro"), Row(t("macro_name"), self.macro_name),
                                        Row(t("timing"), self.timing, subtitle=t("timing_sub"))), self.record_btn, self.macro_list)
        return self.macros_form

    def names(self):
        try:
            return {int(n): str(v) for n, v in json.loads(macro_names_file().read_text("utf-8")).items()}
        except (OSError, ValueError, AttributeError):
            return {}

    def show_macros(self, macros):
        self.macros, names = macros, self.names()
        titles = [names.get(i) or t("macro_n", i + 1) if m else t("empty_slot", i + 1) for i, m in enumerate(macros)]
        rows = []
        for i, m in enumerate(macros):
            if m:
                b = QPushButton(objectName="flat", icon=self.icon("trash"), iconSize=QSize(18, 18), toolTip=t("delete"))
                b.clicked.connect(lambda *_, i=i: self.delete_macro(i))
                rows.append(Row(titles[i], b, subtitle=t("presses", sum(e[1] >> 7 for e in m))))
                b.setAccessibleName(f"{t('delete')} {titles[i]}")
        while (item := self.macro_list.layout().takeAt(0)):
            item.widget().hide()
            item.widget().deleteLater()
        if rows:
            self.macro_list.layout().addWidget(group(t("saved_macros"), *rows))
        self.filling, before = True, self.filling
        self.macro.clear()
        self.macro.addItems(titles)
        self.filling = before

    def eventFilter(self, _, e):
        """While recording, every key goes to the macro and not to the window."""
        if self.recorder and e.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride):
            if e.type() == QEvent.Type.ShortcutOverride:
                e.accept()
            elif not e.isAutoRepeat() and self.recorder.key(evdev_code(e), e.type() == QEvent.Type.KeyPress):
                self.record_btn.setText(t("recording", sum(x[1] >> 7 for x in self.recorder.events)))
            return True
        return False

    def toggle_record(self):
        if not self.recorder:
            if len([m for m in self.macros if m]) >= kmap.SLOTS:
                return self.toast(t("macro_full"))
            self.recorder = kmap.Recorder(self.timing.isChecked())
            self.record_btn.setText(t("recording", 0))
            return
        events, self.recorder = self.recorder.finish(), None
        self.record_btn.setText(t("record"))
        if not events:
            return self.toast(t("macro_none"))
        slot = next((i for i, m in enumerate(self.macros) if not m), len(self.macros))
        self.save_macro(slot, events, self.macro_name.text().strip())

    def delete_macro(self, slot):
        self.save_macro(slot, [], "")

    def save_macro(self, slot, events, name):
        macros = [list(m) for m in self.macros] + [[]] * (slot + 1 - len(self.macros))
        macros[slot] = events

        def done(_):
            names = self.names()
            names[slot] = name
            macro_names_file().parent.mkdir(parents=True, exist_ok=True)
            macro_names_file().write_text(json.dumps(names, ensure_ascii=False), "utf-8")
            self.show_macros(macros)
            self.show_function()
            if events:
                self.macro_name.clear()
                self.toast(t("macro_saved"))
        self.run(lambda kb: kmap.write_macros(kb, macros), done)

    # ---- keys and clock ----
    def keys_page(self):
        self.winlock, self.swap, self.nkro = Switch(), Switch(), Switch()
        self.rate = combo((f"\u2066{r} Hz\u2069" for r in board.RATES), 120)
        self.keys_form = column(
            group(t("key_settings"), Row(t("winlock"), self.winlock, subtitle=t("winlock_sub")), Row(t("swap"), self.swap),
                  Row(t("nkro"), self.nkro, subtitle=t("nkro_sub")), Row(t("rate"), self.rate, subtitle=t("rate_sub"))),
            pill(t("apply"), self.apply_keys, main=True), group(t("clock"), Row(t("sync_row"), button(t("sync"), self.sync))))
        return self.keys_form

    def show_keys(self, s):
        for n in ("winlock", "swap", "nkro"):
            getattr(self, n).setChecked(s[n])
        self.rate.setCurrentIndex(s["rate"])

    def apply_keys(self):
        want = {n: getattr(self, n).isChecked() for n in ("winlock", "swap", "nkro")} | {"rate": self.rate.currentIndex()}

        def done(_):
            self.facts["rate"].setText(self.rate.currentText())
            self.toast(t("applied"))
        self.run(lambda kb: board.write_keys(kb, want), done)

    def sync(self):
        self.run(board.sync_clock, lambda at: self.toast(t("synced", at.strftime("%H:%M"))))

    # ---- info ----
    def about_page(self):
        self.facts = {}

        def rows(*names):
            out = []
            for n in names:
                row = Row(t(n), subtitle="—")
                row.title.setObjectName("small")
                row.sub.setObjectName("")
                self.facts[n] = row.sub
                out.append(row)
            return out
        return column(side_by_side(group(t("identity"), *rows("model", "type", "maker", "usb_id", "firmware")),
                                   group(t("status"), *rows("connection", "battery", "receiver", "screen", "rate", "profile"))))

    def show_info(self, profile, settings, screen, u, power):
        for name, value in {
            "model": f"Redragon K708 ({u['product']})", "type": t("type_v"), "maker": u["maker"].title() or t("unknown"),
            "usb_id": u["id"], "firmware": u["firmware"], "connection": t("wired"),
            "battery": (t("charging", power[0]) if power[1] else f"{power[0]}%") if power else t("unknown"),
            "receiver": t("receiver_v", u["receiver"]) if u["receiver"] else t("none"),
            "screen": t("screen_v", screen.width, screen.height, screen.max_frames) if screen else t("unknown"),
            "rate": f"{board.RATES[settings['rate']]} Hz", "profile": str(profile + 1),
        }.items():
            self.facts[name].setText(value)


def direction():
    QApplication.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.lang == "ar" else Qt.LayoutDirection.LeftToRight)


def first_run():
    """The picture that was already on the keyboard, so it shows from the first start."""
    seed = ASSETS / "on-keyboard.png"
    if MAC and seed.exists() and not k.BACKUP_DIR.exists():
        k.BACKUP_DIR.mkdir(parents=True)
        shutil.copyfile(seed, scr.copy_file())


def application():
    app = QApplication(sys.argv[:1])
    app.setApplicationName("RedDragon Keyboard")
    app.setStyle("Fusion")                              # looks the same everywhere
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyleSheet(CSS.replace("ICONS", (HERE / "icons").as_posix()))
    app.setWindowIcon(QIcon(str(ASSETS / "icon.png")))
    direction()
    return app


def main():
    if "--mic" in sys.argv:
        import k708mic
        return k708mic.main()
    i18n.load()
    first_run()
    app = application()
    usb.ask_permission()
    app.window = Window()
    app.window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
