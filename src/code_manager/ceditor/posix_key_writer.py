import sys
from ..debug import log
import traceback


class GraySection:
    def __enter__(self):
        sys.stdout.write(f"\x1b[90m")
        sys.stdout.flush()
    def __exit__(self, exc_type, exc_val, exc_tb):
        sys.stdout.write(f"\x1b[0m")
        sys.stdout.flush()


class PosixKeyWriter:
    codes = {
        "Up":    "A",
        "Down":  "B",
        "Left":  "D",
        "Right": "C",
        "Home":  "H",
        "End":   "F",
        "Del":   "~",
     }

    ccodes = {
        ("Meta",):         1,
        ("Shift",):        2,
        ("Alt",):          3,
        ("Ctrl",):         5,
        ("Ctrl", "Shift"): 6,
        ("Alt", "Ctrl"):   7,
    }

    def __init__(self, onOutput = None):
        self._buffer = ""
        self._onOutputCallback = onOutput

    def graySection(self):
        return GraySection()

    def clear(self, flush = False):
        self.write("\033[J", flush)

    def clearLine(self, flush = False):
        self.write("\033[K", flush)

    def startSelection(self, flush = False):
        self.write("\033[47;33m", flush)

    def stopSelection(self, flush = False):
        self.write("\033[0m", flush)

    def write(self, content, flush = False):
        if len(content) != 0:
            self._buffer += content
            if self._onOutputCallback is not None:
                self._onOutputCallback(content)
        if flush:
            self.flush()

    def writeKey(self, key, flush = False):
        content = self._key(key)
        self.write(content, flush)

    def flush(self):
        sys.stdout.write(self._buffer)
        self._buffer = ""
        sys.stdout.flush()

    def _key(self, key):
        if len(key.key):
            return key.key

        code = ""
        mods = []
        for ckey in key.ckeys:
            if ckey in self.codes or ckey == "Del" or ckey == "Backspace" or ckey == "Enter":
                code = ckey
            else:
                mods.append(ckey)

        ccode = self.ccodes.get(tuple(sorted(mods)), 0)
        mod   = ";" + str(ccode) if ccode else ""

        if code == "Down":
            return "\x1bD"

        if code in self.codes:
            return "\x1b[" + ("1" + mod if ccode else "") + self.codes[code]

        if code == "Enter":
            return "\n"

        if code == "Del":
            return "\x1b[3" + mod + "~"

        if code == "Backspace":
            return ("\x1b" if ccode else "") + "\x7f"

        if code == "Esc":
            return "\x1b"

        return ""


