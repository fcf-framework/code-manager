import ctypes
from ctypes import POINTER, Structure, byref, c_int, c_short, c_uint, c_ushort, c_void_p, c_wchar
from ctypes import wintypes

from .ceditor_base import CEditorBase

from ..debug import log

STD_OUTPUT_HANDLE = -11

FOREGROUND_BLUE      = 0x0001
FOREGROUND_GREEN     = 0x0002
FOREGROUND_RED       = 0x0004
FOREGROUND_INTENSITY = 0x0008
BACKGROUND_BLUE      = 0x0010
BACKGROUND_GREEN     = 0x0020
BACKGROUND_RED       = 0x0040

SELECTION_ATTRIBUTE  = FOREGROUND_RED | FOREGROUND_GREEN | FOREGROUND_INTENSITY | \
                       BACKGROUND_RED | BACKGROUND_GREEN | BACKGROUND_BLUE

GRAY_ATTRIBUTE  = FOREGROUND_INTENSITY


class Coord(Structure):
    _fields_ = [("x", c_short), ("y", c_short)]

class SmallRect(Structure):
    _fields_ = [("left",   c_short),
                ("top",    c_short),
                ("right",  c_short),
                ("bottom", c_short)]


class CharInfo(Structure):
    _fields_ = [("unicodeChar", c_wchar), ("attributes", c_ushort)]


class ConsoleScreenBufferInfo(Structure):
    _fields_ = [("size",           Coord),
                ("cursorPosition", Coord),
                ("wAttributes",    c_short),
                ("window",         SmallRect),
                ("maxWindowSize",  Coord)]


class ConsoleCursorInfo(Structure):
    _fields_ = [("size", c_uint), ("visible", c_int)]

class CursorHider:
    def __init__(self, outputHandle, kernel32):
        self._outputHandle = outputHandle
        self._kernel32 = kernel32
    def __enter__(self):
        self._visible(False)
    def __exit__(self, exc_type, exc_val, exc_tb):
        self._visible(True)
    def _visible(self, visible):
        cursorInfo = ConsoleCursorInfo()
        self._kernel32.GetConsoleCursorInfo(self._outputHandle, byref(cursorInfo))
        cursorInfo.visible = 1 if visible else 0
        self._kernel32.SetConsoleCursorInfo(self._outputHandle, byref(cursorInfo))

class SelectionSection:
    def __init__(self, outputHandle, kernel32):
        self._outputHandle = outputHandle
        self._kernel32 = kernel32
    def __enter__(self):
        csbi = ConsoleScreenBufferInfo()
        self._kernel32.GetConsoleScreenBufferInfo(self._outputHandle, ctypes.byref(csbi))
        self.originAttrs = csbi.wAttributes
        self._kernel32.SetConsoleTextAttribute(self._outputHandle, SELECTION_ATTRIBUTE)

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._kernel32.SetConsoleTextAttribute(self._outputHandle, self.originAttrs)

class GraySection:
    def __init__(self, outputHandle, kernel32):
        self._outputHandle = outputHandle
        self._kernel32 = kernel32
    def __enter__(self):
        csbi = ConsoleScreenBufferInfo()
        self._kernel32.GetConsoleScreenBufferInfo(self._outputHandle, ctypes.byref(csbi))
        self.originAttrs = csbi.wAttributes
        self._kernel32.SetConsoleTextAttribute(self._outputHandle, GRAY_ATTRIBUTE)

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._kernel32.SetConsoleTextAttribute(self._outputHandle, self.originAttrs)



class WindowsKeyWriter:
    def __init__(self, onOutput = None):
        self._onOutputCallback = onOutput

        kernel32                = ctypes.windll.kernel32
        kernel32.GetStdHandle.restype  = c_void_p
        kernel32.GetStdHandle.argtypes = [c_uint]
        kernel32.GetConsoleScreenBufferInfo.restype  = c_int
        kernel32.GetConsoleScreenBufferInfo.argtypes = [c_void_p, POINTER(ConsoleScreenBufferInfo)]
        kernel32.GetConsoleCursorInfo.restype  = c_int
        kernel32.GetConsoleCursorInfo.argtypes = [c_void_p, POINTER(ConsoleCursorInfo)]
        kernel32.WriteConsoleOutputW.restype   = c_int
        kernel32.WriteConsoleOutputW.argtypes  = [c_void_p, POINTER(CharInfo), Coord, Coord, POINTER(SmallRect)]
        kernel32.WriteConsoleW.restype         = wintypes.BOOL
        kernel32.WriteConsoleW.argtypes        = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
        kernel32.SetConsoleTextAttribute.restype = wintypes.BOOL
        kernel32.SetConsoleTextAttribute.argtypes = [wintypes.HANDLE, wintypes.WORD]
        kernel32.SetConsoleCursorPosition.restype = wintypes.BOOL
        kernel32.SetConsoleCursorPosition.argtypes = [wintypes.HANDLE, Coord]

        kernel32.FillConsoleOutputCharacterW.restype = wintypes.BOOL
        kernel32.FillConsoleOutputCharacterW.argtypes = [
            wintypes.HANDLE, wintypes.WCHAR, wintypes.DWORD,
            Coord, ctypes.POINTER(wintypes.DWORD)
        ]
        kernel32.FillConsoleOutputAttribute.restype = wintypes.BOOL
        kernel32.FillConsoleOutputAttribute.argtypes = [
            wintypes.HANDLE, wintypes.WORD, wintypes.DWORD,
            Coord, ctypes.POINTER(wintypes.DWORD)
        ]

        self._kernel32 = kernel32
        self._output   = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

        info             = ConsoleScreenBufferInfo()
        info.wAttributes = 0x0007
        self._console    = bool(kernel32.GetConsoleScreenBufferInfo(self._output, byref(info)))

        if self._console:
            self._width  = max(int(info.size.x), 1)
            self._height = max(int(info.size.y), 1)
        else:
            self._width  = 80
            self._height = 25

        self._defaultAttribute = int(info.wAttributes) & 0x00FF
        self._attribute        = self._defaultAttribute


        self._deferred         = []

    def graySection(self):
        return GraySection(self._output, self._kernel32)

    def clear(self, flush = False):
        self._deferred.append({"clear": True})
        if flush:
            self.flush()

    def clearLine(self, flush = False):
        self._deferred.append({"clearLine": True})
        if flush:
            self.flush()

    def startSelection(self, flush = False):
        self._attribute = SELECTION_ATTRIBUTE

    def stopSelection(self, flush = False):
        self._attribute = self._defaultAttribute

    def write(self, content, flush = False):
        self._deferred.append({"content": content, "attributes": self._attribute})
        if flush:
            self.flush()

    def writeKey(self, key, flush = False):
        if len(key.key):
            self.write(key.key, flush)
            return

        movementKeys = ["Up", "Down", "Left", "Right", "Enter"]
        for i in range(len(movementKeys)):
            if key.isKeys([movementKeys[i]]):
                self._deferred.append({"key": key, "attributes": self._attribute})
                break

        if flush:
            self.flush()

    def flush(self):
        if not self._console:
            return


        cursorHider = CursorHider(self._output, self._kernel32)
        with cursorHider:
            position   = CEditorBase.Position()
            content    = ""
            contentAtt = self._defaultAttribute

            def appendContent(newContent, newAttr):
                nonlocal content, contentAtt
                if contentAtt != newAttr:
                    flushContent()
                content    += newContent
                contentAtt = newAttr

            def flushContent():
                nonlocal content, contentAtt
                if len(content) == 0:
                    return
                written = wintypes.DWORD(0)
                if contentAtt != self._defaultAttribute:
                    selectionSection = SelectionSection(self._output, self._kernel32)
                    with selectionSection:
                        self._kernel32.WriteConsoleW(self._output, content, len(content), ctypes.byref(written), None)
                else:
                    self._kernel32.WriteConsoleW(self._output, content, len(content), ctypes.byref(written), None)
                contentAtt = self._defaultAttribute
                content    = ""


            def flushPosition():
                nonlocal position
                if not position.empty():
                    self._move(position)
                    position.clear()
 

            for item in self._deferred:
                if "content" in item:
                    flushPosition()
                    appendContent(item["content"], item["attributes"] if "attributes" in item else self._defaultAttribute)
                if "key" in item:
                    if item["key"].isKeys(["Enter"]):
                        flushPosition()
                        appendContent("\n", self._defaultAttribute)
                    elif item["key"].isKeys(["Left"]):
                        flushContent()
                        position.col -= 1
                    elif item["key"].isKeys(["Right"]):
                        flushContent()
                        position.col += 1
                    elif item["key"].isKeys(["Down"]):
                        flushContent()
                        position.row += 1
                    elif item["key"].isKeys(["Up"]):
                        flushContent()
                        position.row -= 1
                if "clear" in item and item["clear"]:
                    flushPosition()
                    flushContent()
                    csbi = ConsoleScreenBufferInfo()
                    self._kernel32.GetConsoleScreenBufferInfo(self._output, ctypes.byref(csbi))
                    pos  = self._cursorPosition(position)
                    width = csbi.size.x
                    height = csbi.size.y
                    cells_to_clear = (width - pos.x) + width * (height - pos.y - 1)
                    if cells_to_clear > 0:
                        written = wintypes.DWORD(0)
                        self._kernel32.FillConsoleOutputCharacterW(
                            self._output, ' ', cells_to_clear, pos, ctypes.byref(written)
                        )
                        self._kernel32.FillConsoleOutputAttribute(
                            self._output, csbi.wAttributes, cells_to_clear, pos, ctypes.byref(written)
                        )
                    position.clear()
                if "clearLine" in item and item["clearLine"]:
                    flushPosition()
                    flushContent()
                    csbi = ConsoleScreenBufferInfo()
                    self._kernel32.GetConsoleScreenBufferInfo(self._output, ctypes.byref(csbi))
                    pos  = self._cursorPosition(position)
                    width = csbi.size.x
                    cells_to_clear = width - pos.x
                    if cells_to_clear > 0:
                        written = wintypes.DWORD(0)
                        self._kernel32.FillConsoleOutputCharacterW(
                            self._output, ' ', cells_to_clear, pos, ctypes.byref(written)
                        )
                        self._kernel32.FillConsoleOutputAttribute(
                            self._output, csbi.wAttributes, cells_to_clear, pos, ctypes.byref(written)
                        )
                    position.clear()

            flushPosition()
            flushContent()

            self._deferred = []

    def _cursorPosition(self, position):
        csbi = ConsoleScreenBufferInfo()
        self._kernel32.GetConsoleScreenBufferInfo(self._output, ctypes.byref(csbi))
        if not position.empty():
            winpos = Coord()
            winpos.x = csbi.cursorPosition.x + position.col
            winpos.y = csbi.cursorPosition.y + position.row
            res = self._kernel32.SetConsoleCursorPosition(self._output, winpos)
            if res == 0:
                winpos.x = 0
                self._kernel32.SetConsoleCursorPosition(self._output, winpos)
            csbi.cursorPosition = winpos
        return csbi.cursorPosition

    def _move(self, position):
        csbi = ConsoleScreenBufferInfo()
        self._kernel32.GetConsoleScreenBufferInfo(self._output, ctypes.byref(csbi))
        winpos = csbi.cursorPosition
        winpos.x = winpos.x + position.col
        winpos.y = winpos.y + position.row
        res = self._kernel32.SetConsoleCursorPosition(self._output, winpos)
        if res == 0:
            winpos.x = 0
            res = self._kernel32.SetConsoleCursorPosition(self._output, winpos)
            if res == 0 and position.row > 0:
                content = ""
                for i in range(0, position.row):
                    content += "\r\n"
                written = wintypes.DWORD(0)
                res = self._kernel32.WriteConsoleW(self._output, content, len(content), ctypes.byref(written), None)

