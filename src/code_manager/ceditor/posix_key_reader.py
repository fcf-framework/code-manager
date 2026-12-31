import sys
import os
import re
import select
import termios
import tty

from .ceditor_base import CEditorBase

from ..debug import log

class PosixKeyReader:
    def __init__(self):
        self.lastState = None
        self._buffer = b""
        self._esc = b""
        pass
    def __enter__(self):
        self.lastState = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
    def __exit__(self, exc_type, exc_val, exc_tb):
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.lastState)
    def read(self, editor):
        self._buffer = b""
        self._esc = b""
        while True:
            if select.select([sys.stdin,],[],[], 0.1)[0]:
                editor.updateWidth()
                c = os.read(sys.stdin.fileno(), 1)

                resKey = self._readByte(c)
                if resKey is not None:
                    return resKey
            else:
                editor.updateWidth()
                if len(self._esc):
                    ckeys = self._convertEsc(self._esc)
                    if not ckeys.isEmpty():
                        return ckeys
                self._buffer = b""
                self._esc = b""

    def _readByte(self, char):
        self._buffer += char

        if self._buffer == b"\x00":
            return CEditorBase.Key(" ", ["Ctrl"])
        curlen=1
        if self._buffer[0] & 0x80 and self._buffer[0] & 0x40:
            if self._buffer[0] & 0x20:
                if self._buffer[0] & 0x10:
                    curlen = 4
                else:
                    curlen = 3
            else:
                curlen = 2

        if len(self._buffer) < curlen:
            return None


        if self._buffer == b"\x19":
            return CEditorBase.Key("y", ["Ctrl"])
        elif len(self._esc) == 0 and ord(char) == 27:
            self._esc += self._buffer
            self._buffer = b""
        elif (
                (len(self._esc) == 1 and ord(char) == 79) or                      # char 79 == O
                (len(self._esc) == 1 and ord(char) == 91) or                      # char 91 == [
                (len(self._esc) >= 2 and ord(char) >= 48 and ord(char) <= 57) or  # char 48 == 0 and char 57 == 9
                (len(self._esc) >= 3 and ord(char) == 59) ):                      # char 59 == ;
            self._esc += self._buffer
            self._buffer = b""
        elif len(self._esc) >= 1:
            self._esc += self._buffer
            self._buffer = b""
            ckeys = self._convertEsc(self._esc)
            if not ckeys.isEmpty():
                return ckeys
            self._buffer = b""
            self._esc = b""
        elif self._buffer[0] == 10:
            self._buffer = b""
            self._esc    = b""
            return CEditorBase.Key("", ["Enter"])
        elif self._buffer[0] == 127:
            self._buffer = b""
            self._esc    = b""
            return CEditorBase.Key("", ["Backspace"])
        else:
            try:
                key = self._buffer.decode("utf-8")
                self._buffer = b""
                self._esc    = b""
                if len(key):
                    return CEditorBase.Key(key)
            except Exception as e:
                return None
        return None
    def _convertEsc(self, esc):
        key = self._convertEscPre(esc)
        if key.key == "\n":
            key.key = ""
            key.ckeys.append("Enter")
        return key

    def _convertEscPre(self, esc):
        esc = esc[1:]

        if len(esc) == 0:
            return CEditorBase.Key("", ["Esc"])

        ccode = 0
        code  = b""
        match = re.search(rb'\[(\d);(\d)(.+)', esc)
        if match:
            ccode = int(match.group(2).decode("utf-8"))
            code =  match.group(1) + match.group(3)
        if not match:
            match = re.search(rb'\[(\d)(.+)', esc)
            if match:
                ccode = 0
                code  = match.group(1) + match.group(2)
        if not match:
            match = re.search(rb'\[(.+)', esc)
            if match:
                ccode = 0
                code  = match.group(1)
        if not match:
            skey = esc.decode("utf-8")
            return CEditorBase.Key(skey, ["Alt"])

        if len(code) == 0:
            return CEditorBase.Key()

        codes = {
            b"B":  "Down",
            b"1B":  "Down",
            b"A":  "Up",
            b"1A":  "Up",
            b"D":  "Left",
            b"1D":  "Left",
            b"C":  "Right",
            b"1C":  "Right",
            b"3~": "Del",
            b"1H":  "Home",
            b"1~": "Home",
            b"1F":  "End",
            b"4~": "End",
            b"1F":  "End",
            b"5~": "PgUp",
            b"6~": "PgDown",
            b"2~": "Ins",
         }

        ccodes = {
            1: ["Meta"],
            2: ["Shift"],
            3: ["Alt"],
            5: ["Ctrl"],
            6: ["Ctrl", "Shift"],
            7: ["Alt", "Ctrl"],
        }

        res = CEditorBase.Key()

        if code in codes:
            res.ckeys.append(codes[code])
        else:
            return CEditorBase.Key()

        if ccode in ccodes:
            res.ckeys += ccodes[ccode]

        return res


