import ctypes
from ctypes import POINTER, Structure, Union, byref, c_char, c_int, c_short, c_ushort, c_uint, c_void_p, c_wchar

from .ceditor_base import CEditorBase

from ..debug import log


STD_INPUT_HANDLE = -10

WAIT_OBJECT_0 = 0x00000000

KEY_EVENT                = 0x0001
MOUSE_EVENT              = 0x0002
WINDOW_BUFFER_SIZE_EVENT = 0x0004
MENU_EVENT               = 0x0008
FOCUS_EVENT              = 0x0010

ENABLE_PROCESSED_INPUT = 0x0001
ENABLE_LINE_INPUT      = 0x0002
ENABLE_ECHO_INPUT      = 0x0004
ENABLE_MOUSE_INPUT     = 0x0010

LEFT_ALT_PRESSED   = 0x0001
RIGHT_ALT_PRESSED  = 0x0002
LEFT_CTRL_PRESSED  = 0x0008
RIGHT_CTRL_PRESSED = 0x0004
SHIFT_PRESSED      = 0x0010

VK_BACK     = 0x08
VK_RETURN   = 0x0D
VK_ESCAPE   = 0x1B
VK_PRIOR    = 0x21
VK_NEXT     = 0x22
VK_END      = 0x23
VK_HOME     = 0x24
VK_LEFT     = 0x25
VK_UP       = 0x26
VK_RIGHT    = 0x27
VK_DOWN     = 0x28
VK_SPACE    = 0x20
VK_DELETE   = 0x2E
VK_INSERT   = 0x2D
VK_A        = 0x41
VK_Z        = 0x5A


class Coord(Structure):
    _fields_ = [("x", c_short), ("y", c_short)]


class KeyChar(Union):
    _fields_ = [("unicodeChar", c_wchar), ("asciiChar", c_char)]


class KeyEventRecord(Structure):
    _fields_ = [("bKeyDown",          c_int),
                ("wRepeatCount",      c_ushort),
                ("wVirtualKeyCode",   c_ushort),
                ("wVirtualScanCode",  c_ushort),
                ("uChar",             KeyChar),
                ("dwControlKeyState", c_uint)]


class MouseEventRecord(Structure):
    _fields_ = [("mousePosition",     Coord),
                ("dwButtonState",     c_uint),
                ("dwControlKeyState", c_uint),
                ("dwEventFlags",      c_uint)]


class InputUnion(Union):
    _fields_ = [("keyEvent", KeyEventRecord),
                ("mouseEvent", MouseEventRecord)]


class InputRecord(Structure):
    _fields_ = [("eventType", c_ushort), ("record", InputUnion)]


class WindowsKeyReader:
    codes = {
        VK_BACK:   "Backspace",
        VK_RETURN: "Enter",
        VK_ESCAPE: "Esc",
        VK_DELETE: "Del",
        VK_HOME:   "Home",
        VK_END:    "End",
        VK_INSERT: "Ins",
        VK_PRIOR:  "PgUp",
        VK_NEXT:   "PgDown",
        VK_LEFT:   "Left",
        VK_UP:     "Up",
        VK_RIGHT:  "Right",
        VK_DOWN:   "Down",
     }

    def __init__(self):
        kernel32                = ctypes.windll.kernel32
        kernel32.GetStdHandle.restype  = c_void_p
        kernel32.GetStdHandle.argtypes = [c_uint]
        kernel32.GetConsoleMode.restype  = c_int
        kernel32.GetConsoleMode.argtypes = [c_void_p, POINTER(c_uint)]
        kernel32.SetConsoleMode.restype  = c_int
        kernel32.SetConsoleMode.argtypes = [c_void_p, c_uint]
        kernel32.WaitForSingleObject.restype  = c_uint
        kernel32.WaitForSingleObject.argtypes = [c_void_p, c_uint]
        kernel32.ReadConsoleInputW.restype  = c_int
        kernel32.ReadConsoleInputW.argtypes = [c_void_p, POINTER(InputRecord), c_uint, POINTER(c_uint)]

        self._kernel32 = kernel32
        self._input    = kernel32.GetStdHandle(STD_INPUT_HANDLE)
        self.lastState = None
        self._keys     = []

    def __enter__(self):
        self.lastState = c_uint(0)
        self._kernel32.GetConsoleMode(self._input, byref(self.lastState))

        mode  = self.lastState.value & ~(ENABLE_LINE_INPUT | ENABLE_ECHO_INPUT)
        mode |= ENABLE_PROCESSED_INPUT
        self._kernel32.SetConsoleMode(self._input, mode)

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.lastState is not None:
            self._kernel32.SetConsoleMode(self._input, self.lastState.value)
            self.lastState = None
        self._keys = []

    def read(self, editor):
        while True:
            if len(self._keys) == 0:
                self._readEvents()

            if len(self._keys):
                key = self._keys.pop(0)
                return key

            editor.updateWidth()


    def _readEvents(self):
        if not self._waitInput():
            return

        records = (InputRecord * 64)()
        count   = c_uint(0)
        if not self._kernel32.ReadConsoleInputW(self._input, records, 64, byref(count)):
            return

        for index in range(0, count.value):
            record = records[index]
            if record.eventType != KEY_EVENT:
                continue

            key = self._convertKey(record.record.keyEvent)
            if key is not None and not key.isEmpty():
                self._keys.append(key)

    def _waitInput(self, milliseconds = 100):
        return self._kernel32.WaitForSingleObject(self._input, milliseconds) == WAIT_OBJECT_0

    def _convertKey(self, event):
        if not event.bKeyDown:
            return None

        state = event.dwControlKeyState
        vk    = event.wVirtualKeyCode

        ctrl  = bool(state & (LEFT_CTRL_PRESSED | RIGHT_CTRL_PRESSED))
        alt   = bool(state & (LEFT_ALT_PRESSED | RIGHT_ALT_PRESSED))
        shift = bool(state & SHIFT_PRESSED)

        code = self.codes.get(vk)

        if code is not None:
            ckeys = [code]
            if ctrl:  ckeys.append("Ctrl")
            if alt:   ckeys.append("Alt")
            if shift: ckeys.append("Shift")
            return CEditorBase.Key("", ckeys)

        if ctrl or alt:
            ckeys = []
            key   = ""
            if ctrl: ckeys.append("Ctrl")
            if alt:  ckeys.append("Alt")
            if VK_A <= vk <= VK_Z or vk == VK_SPACE:
                key = str(chr(vk)).lower()
            elif 0x30 <= vk <= 0x39:
                ckeys.append(chr(vk))
            return CEditorBase.Key(key, ckeys)

        char = self._char(event)
        if len(char) == 0:
            return None

        return CEditorBase.Key(char)

    def _char(self, event):
        try:
            char = event.uChar.unicodeChar
        except Exception:
            return ""

        if len(char) != 1 or ord(char) < 32 or ord(char) == 127:
            return ""

        return char
