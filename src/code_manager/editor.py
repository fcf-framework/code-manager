#!/usr/bin/env python3
import unittest
import copy
import sys
import os
import re
import tty
import termios
import select
import datetime
import pyte


import traceback


def append_text_to_file(file_path, text_to_append):
    now = datetime.datetime.now()
    try:
        with open(file_path, 'a') as file:
            file.write(str(now) + ": " + text_to_append + '\n')
    except Exception as e:
        print(f"Error: {e}", flush=True)
def log(text):
    append_text_to_file("log.txt", text)


class CEditor:

    class Position:
        def __init__(self, row = 0, col = 0):
            self.col = col
            self.row = row

        def less(self, position):
            return self.row < position.row or (self.row == position.row and self.col < position.col)

    class Options:
        def __init__(self):
            self.frame           = [CEditor.Position(), CEditor.Position()]
            self.enableFrame     = False
            self.firstLinePrefix = ""
            self.onTick          = None
            self.onKey           = None
            self.onOutputData    = None
            self.width           = 0
            self.prefix          = ""

    class OutputData:
        def __init__(self, data =""):
            self.data = data

    class Key:
        def __init__(self, key="", ckeys = []):
            self.key = key
            self.ckeys = copy.deepcopy(ckeys)
        def isEmpty(self):
            return len(self.key) == 0 and len(self.ckeys) == 0
        def isKeys(self, keys):
            if len(keys) == 0:
                return True
            for key in keys:
                if len(key) == 0:
                    continue
                elif len(key) == 1 and key == self.key:
                    continue
                elif key in self.ckeys:
                    continue
                return False
            return True


    class KeyReader:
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
        def readByte(self, char):
            self._buffer += char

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

            if len(self._esc) == 0 and ord(char) == 27:
                self._esc += self._buffer
                self._buffer = b""
            elif (
                    (len(self._esc) == 1 and ord(char) == 79) or                   # char 79 == O
                    (len(self._esc) == 1 and ord(char) == 91) or                   # char 91 == [
                    (len(self._esc) >= 2 and ord(char) >= 48 and ord(char) <= 57) or  # char 48 == 0 and char 57 == 9
                    (len(self._esc) >= 3 and ord(char) == 59) ):                   # char 59 == ;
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
                return CEditor.Key("", ["Enter"])
            elif self._buffer[0] == 127:
                self._buffer = b""
                self._esc    = b""
                return CEditor.Key("", ["Backspace"])
            else:
                key = self._buffer.decode("utf-8")
                self._buffer = b""
                self._esc    = b""
                if len(key):
                    return CEditor.Key(key)
            return None
        def read(self, editor):
            self._buffer = b""
            self._esc = b""
            while True:
                if select.select([sys.stdin,],[],[], 0.1)[0]:
                    editor.updateWidth()
                    c = os.read(sys.stdin.fileno(), 1)
                    resKey = self.readByte(c)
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

        def _convertEsc(self, esc):
            esc = esc[1:]

            if len(esc) == 0:
                return CEditor.Key("", ["Esc"])

            ccode = 0
            code  = b""
            match = re.search(rb'\[(\d);(\d)(.+)', esc)
            if match:
                ccode = int(match.group(2).decode("utf-8"))
                code  = match.group(3)
            if not match:
                match = re.search(rb'\[(\d)(.+)', esc)
                if match:
                    ccode = 0
                    code  = match.group(2)
            if not match:
                match = re.search(rb'\[(.+)', esc)
                if match:
                    ccode = 0
                    code  = match.group(1)
            if not match:
                skey = esc.decode("utf-8")
                return CEditor.Key(skey, ["Alt"])

            if len(code) == 0:
                return CEditor.Key()

            codes = {
                b"B": "Down",
                b"A": "Up",
                b"D": "Left",
                b"C": "Right",
                b"~": "Del",
                b"H": "Home",
                b"F": "End",
            }

            ccodes = {
                1: ["Meta"],
                2: ["Shift"],
                3: ["Alt"],
                5: ["Ctrl"],
                6: ["Ctrl", "Shift"],
                7: ["Alt", "Ctrl"],
            }

            res = CEditor.Key()

            if code in codes:
                res.ckeys.append(codes[code])
            else:
                return CEditor.Key()

            if ccode in ccodes:
                res.ckeys += ccodes[ccode]

            return res

    class KeyWriter:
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

        def write(self, key):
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

    def __init__(self):
        self._options               = CEditor.Options()
        self._writer                = CEditor.KeyWriter()
        self._actualWidth           = self._canvWidth()
        self._lastChangeWidthTime   = None
        self._lastChangeWidthValue  = None
        self._selection             = [None, None]
        self._run                   = False
        self._reset()

    def stop(self):
        self._stop = True

    class ReaderSession:
        def __init__(self, editor):
            self.editor = editor
        def __enter__(self):
            self.editor._run = True
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.editor._run = False

    def read(self, reset = True):
        readSession = CEditor.ReaderSession(self)
        with readSession:
            options = copy.deepcopy(self._options)

            if reset:
                self._reset()
                self._clearSel()
                self._update(None, None, None, True)
            self._stop = False
            reader = CEditor.KeyReader()
            with reader:
                while not self._stop:
                    key = reader.read(self)

                    if self._stop:
                        break

                    if options.onTick:
                        options.onTick(self)

                    if self._stop:
                        break

                    continueFlag = True
                    if options.onKey:
                        continueFlag = options.onKey(self, key)

                    if self._stop:
                        break

                    if continueFlag is False:
                        continue

                    if len(key.key):
                        self._pressChar(key)
                    elif len(key.ckeys):
                        self._pressCtl(key)
            if reset:
                self.setPosition(CEditor.Position( len(self._lines), len(self._lines[-1])))

            return "\n".join(self._lines)

    def content(self, content = None):
        if content is not None:
            content = content.replace("\r\n", "\n")
            lines   = content.split("\n")
            if self._run:
                self._update(None, lines, None)
        return "\n".join(self._lines)

    def options(self, options = None):
        if options is not None:
            options = copy.deepcopy(options)
            if self._run:
                self._update(options, None, None)
            else:
                self._options = options
        return copy.deepcopy(self._options)


    def updateWidth(self):
        newWidth = self._canvWidth()
        if newWidth == self._width():
            return

        curTime = time.monotonic()

        if self._lastChangeWidthTime is None or self._lastChangeWidthValue != newWidth:
            self._lastChangeWidthTime = curTime
            self._lastChangeWidthValue = newWidth
            return

        if (curTime - self._lastChangeWidthTime) < 0.3:
            return

        self._lastChangeWidthTime   = None
        self._lastChangeWidthValue  = None
        self._actualWidth           = newWidth

        self._update(None, None, newWidth)

    def _update(self, options = None, lines = None, screenWidth = None, isStart = False):
        originPosition = CEditor.Position(self._position.row, self._position.col)

        originLines          = self._lines;
        fullLines            = self._options.prefix.split("\n")
        prefixPosition       = CEditor.Position(len(fullLines) - 1, len(fullLines[-1]))
        fullLines[-1]       += self._lines[0]
        if len(self._lines) > 0:
            fullLines += self._lines[1:]

        originPrefix         = self._options.prefix
        self._options.prefix = ""

        if not isStart:
            if self._position.row == 0:
                self._position.col += prefixPosition.col
            if screenWidth != None:
                if self._position.col > screenWidth-1:
                    self._position.col = screenWidth-1
            self._position.row += prefixPosition.row
        self._lines        = fullLines
        self.setPosition(CEditor.Position(0, 0), True)

        sys.stdout.write("\033[J")

        if options is not None:
            if options.prefix != self._options.prefix:
                newFullLines         = options.prefix.split("\n")
                newPrefixPosition    = CEditor.Position(len(newFullLines) - 1, len(newFullLines[-1]))
                newFullLines[-1]    += originLines[0]
                if len(originLines) > 0:
                    newFullLines += originLines[1:]
                self._lines        = newFullLines
                originPrefix       = options.prefix
                prefixPosition     = newPrefixPosition

        self._draw(self._position, False, True)

        self.setPosition(prefixPosition)

        if options is not None:
            self._options = options

        self._position.row   = 0
        self._position.col   = 0
        self._lines          = originLines
        self._options.prefix = originPrefix

        if lines is not None:
            self._draw(self._position, True)
            self._lines = lines
            self._draw(self._position, False)

        self.setPosition(originPosition, True)

    def _canvWidth(self):
        if not self._options.width:
            return int(os.get_terminal_size().columns)
        else:
            return self._options.width

    def _width(self):
        if not self._options.width:
            return self._actualWidth
        else:
            return self._options.width

    def _outputCol(self, position = None):
        if position is None:
            position = self._position;
        if position.row != 0:
            return position.col
        else:
            return position.col + len(self._options.prefix.split("\n").pop())

    def _canvCol(self, position = None):
        outputCol = self._outputCol(position)
        width     = self._width()
        return outputCol % width

    def _reset(self):
        self._stop     = False
        self._lines    = [""]
        self._position = CEditor.Position()

    def _isAutoFillMode(self):
        return self._options.width == 0

    def _draw(self, position, clear, flush = False):
        width                = self._width()
        currentPosition      = CEditor.Position(position.row, position.col)
        resultOffsetPosition = CEditor.Position(0, self._canvCol(position))
        for row in range(position.row, len(self._lines)):
            currentPosition.row = row
            currentPosition.col = position.col if row == position.row else 0

            if row != position.row:
                offsetCol    = self._canvCol( CEditor.Position(currentPosition.row-1, len(self._lines[currentPosition.row-1])) )
                movePosition = CEditor.Position(1, -offsetCol)
                self._moveScreenPostion(movePosition, not clear)
                resultOffsetPosition.row += 1
                resultOffsetPosition.col = 0

            startCol = currentPosition.col
            for col in range(currentPosition.col, len(self._lines[row])):
                currentPosition.col = col
                resultOffsetPosition.col += 1
                if clear:
                    self._output(" ")
                else:
                    issel = False
                    if self._selection[0] is not None:
                        ls = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]
                        rs = self._selection[1] if self._selection[0].less(self._selection[1]) else self._selection[0]
                        issel = (row > ls.row or (row == ls.row and col >=  ls.col)) and \
                                (row < rs.row or (row == rs.row and col <= rs.col))
                    if issel:
                        self._output("\033[47;33m")
                    self._output(self._lines[row][col])
                    if issel:
                        self._output("\033[0m")
 
                nextPosition = CEditor.Position(currentPosition.row, currentPosition.col+1)
                canvCol = self._canvCol(nextPosition)
                outputCol = self._outputCol(nextPosition)
                if outputCol != 0 and canvCol == 0:
                    resultOffsetPosition.row += 1
                    resultOffsetPosition.col = 0
                    if not self._isAutoFillMode():
                        movePosition = CEditor.Position(1, -width)
                        self._moveScreenPostion(movePosition, True)
                    else:
                        self._output(" ")
                        movePosition = CEditor.Position(0, -1)
                        self._moveScreenPostion(movePosition, True)

        screenOffset     = CEditor.Position()
        screenOffset.row = -resultOffsetPosition.row
        screenOffset.col = -resultOffsetPosition.col + self._canvCol(position)
        self._moveScreenPostion(screenOffset, True)

        if flush:
            self._output("", True)

    def getPosition(self):
        return CEditor.Position(self._position.row, self._position.col)

    def toCanvPosition(self, position):
        position = CEditor.Position(position.row, position.col)
        if position.col < 0:
            position.col = 0
        if position.row < 0:
            position.row = 0
            position.col = 0
        elif position.row >= len(self._lines):
            position.row = len(self._lines)-1
            position.col = len(self._lines[position.row])
        elif position.col > len(self._lines[position.row]):
            position.col = len(self._lines[position.row])

        canvPosition = CEditor.Position(0, 0)
        for row in range(0, position.row):
            canvPosition.row += self._canvSubrow( CEditor.Position(row, len(self._lines[row])), True)
            canvPosition.row += 1
        canvPosition.row += self._canvSubrow( CEditor.Position(position.row, position.col), True )
        canvPosition.col  = self._canvCol( CEditor.Position(position.row, position.col) )
        return canvPosition

    def fromCanvPosition(self, canvPosition):
        width               = self._width()
        canvPosition        = CEditor.Position(canvPosition.row, canvPosition.col)
        if canvPosition.row < 0:
            canvPosition.row = 0
            canvPosition.col = 0
        canvPosition.col    = min(canvPosition.col, width-1)
        canvPosition.col    = max(canvPosition.col, 0)


        firstCol = self._canvCol( CEditor.Position(0, 0) )
        firstRow = self._canvSubrow( CEditor.Position(0, 0), True )
        if canvPosition.row < firstRow:
            canvPosition.row = firstRow
            canvPosition.col = firstCol

        currentCanvRow = 0
        currentCanvCol = 0
        currentRow     = 0
        for currentRow in range(0, len(self._lines)):
            if currentRow == len(self._lines) - 1:
                break;
            subrows = self._canvSubrow( CEditor.Position(currentRow, len(self._lines[currentRow])), True )
            if currentCanvRow + subrows + 1 > canvPosition.row:
                break
            currentCanvRow += subrows
            currentCanvRow += 1

        currentOutputPrefix = self._outputCol( CEditor.Position(currentRow, 0) )
        currentCanvRow     += currentOutputPrefix // width
        currentCanvCol     += currentOutputPrefix % width
        if currentCanvRow > canvPosition.row:
            return CEditor.Position(0, 0)

        canvRowOffset = canvPosition.row - currentCanvRow
        if canvRowOffset != 0:
            lineSubRow = self._canvSubrow( CEditor.Position(currentRow, len(self._lines[currentRow])) )
            if canvRowOffset > lineSubRow:
                return CEditor.Position(currentRow, len(self._lines[currentRow]))

        currentCol = (canvRowOffset * width) - currentCanvCol + canvPosition.col
        currentCol = min(currentCol, len(self._lines[currentRow]))
        currentCol = max(currentCol, 0)
        return CEditor.Position(currentRow, currentCol)



    def setPosition(self, position, flush = False, test = False):
        position = CEditor.Position(position.row, position.col)
        if position.col < 0:
            position.col = 0
        if position.row < 0:
            position.row = 0
            position.col = 0
        elif position.row >= len(self._lines):
            position.row = len(self._lines)-1
            position.col = len(self._lines[position.row])
        elif position.col > len(self._lines[position.row]):
            position.col = len(self._lines[position.row])

        direct             = position.row > self._position.row or (position.row == self._position.row and position.col >=  self._position.col)
        if direct:
            self.setPositionFront(position, test)
        else:
            self.setPositionBack(position, test)
        if flush:
            self._output("", True)

    def setPositionFront(self, position, test):
        width              = self._width()
        startOffsetCol     = self._canvCol(self._position)
        endOffsetCol       = self._canvCol(position)
        canvOffsetPosition = CEditor.Position(0, 0)

        for row in range(self._position.row, position.row + 1):
            canvOffsetPosition.row += 1 if row != self._position.row else 0
            length                  = len(self._lines[row])
            if row == self._position.row:
                length -= self._position.col
                length += startOffsetCol
            if row == position.row:
                length -= len(self._lines[row]) - position.col
            canvOffsetPosition.row += length // width

        canvOffsetPosition.col = endOffsetCol - startOffsetCol;

        self._moveScreenPostion(canvOffsetPosition)

        self._position.row = position.row
        self._position.col = position.col
        pass

    def setPositionBack(self, position, test):
        width              = self._width()
        startOffsetCol     = self._canvCol(self._position)
        endOffsetCol       = self._canvCol(position)
        canvOffsetPosition = CEditor.Position(0, 0)

        for row in range(self._position.row, position.row - 1, -1):
            canvOffsetPosition.row -= 1 if row != self._position.row else 0
            length                  = len(self._lines[row])
            if row == position.row:
                length -= position.col
                length += endOffsetCol
            if row == self._position.row:
                length -= len(self._lines[row]) - self._position.col
            canvOffsetPosition.row -= length // width

        canvOffsetPosition.col = endOffsetCol - startOffsetCol;

        self._moveScreenPostion(canvOffsetPosition)

        self._position.row = position.row
        self._position.col = position.col


    def _put(self, key):
        width     = self._width()
        outputCol = self._outputCol()
        canvCol   = self._canvCol()

        origLine                        = self._lines[self._position.row]
        leftText                        = self._lines[self._position.row][:self._position.col]
        rightText                       = self._lines[self._position.row][self._position.col:]

        if False and outputCol + len(rightText) + 1 < width:
            self._lines[self._position.row] = leftText + key.key + rightText
            self._output(key.key, True)
            self._position.col += 1
            for c in rightText:
                self._output(c, False)
            for c in rightText:
                output = self._writer.write(CEditor.Key("", ["Left"]))
                self._output(output, False)
            self._output("", True)
        else:
            self._draw(self._position, True, True)
            self._lines[self._position.row] = leftText + key.key + rightText
            self._draw(self._position, False, True)
            self.setPosition(CEditor.Position(self._position.row, self._position.col+1), True)
            self._output("", True)

        self._clearSel()

    def _moveScreenPostion(self, offset, editMode = False, flush = False):
        if offset.row >= 0:
            for i in range(offset.row):
                if  not editMode:
                    output = self._writer.write(CEditor.Key("", ["Down"]))
                    self._output(output)
                else:
                    self._output("\n")
        else:
            for i in range(-offset.row):
                output = self._writer.write(CEditor.Key("", ["Up"]))
                self._output(output)

        if offset.col >= 0:
            for i in range(offset.col):
                output = self._writer.write(CEditor.Key("", ["Right"]))
                self._output(output)
        else:
            for i in range(-offset.col):
                output = self._writer.write(CEditor.Key("", ["Left"]))
                self._output(output)

        if flush:
            self._output("", True)


    def _pressChar(self, key):
        self._put(key)

    def _pressCtl(self, key):
        if key.ckeys == ["Left"]:
            self._pressLeft()
        if key.ckeys == ["Right"]:
            self._pressRight()
        if key.ckeys == ["Up"]:
            self._pressUp()
        if key.ckeys == ["Down"]:
            self._pressDown()
        if key.ckeys == ["Enter"]:
            self._pressEnter()
        if key.ckeys == ["Backspace"]:
            self._pressBackspace()
        if key.ckeys == ["Del"]:
            self._pressDel()
        if key.ckeys == ["Home"]:
            self._pressHome()
        if key.ckeys == ["End"]:
            self._pressEnd()
        if key.isKeys(["Shift", "Right"]):
            self._pressSelRight()
        if key.isKeys(["Shift", "Left"]):
            self._pressSelLeft()
        if key.isKeys(["Shift", "Up"]):
            self._pressSelUp()
        if key.isKeys(["Shift", "Down"]):
            self._pressSelDown()

    def _pressEnter(self):
        leftText                        = self._lines[self._position.row][:self._position.col]
        rightText                       = self._lines[self._position.row][self._position.col:]
        self._draw(self._position, True, True)

        self._lines[self._position.row] = leftText
        self._lines.insert(self._position.row+1, rightText)
        self._draw(self._position, False, True)
        self.setPosition(CEditor.Position(self._position.row+1, 0), True)
        self._clearSel()

    def _pressLeft(self, selectionHandle = True):
        if self._position.col:
            canvCol = self._canvCol(self._position)
            if canvCol != 0:
                self._position.col -= 1
                output = self._writer.write(CEditor.Key("", ["Left"]))
                self._output(output, True)
            else:
                self._position.col -= 1
                width = self._width()
                canvOffset = CEditor.Position(-1, width-1)
                self._moveScreenPostion(canvOffset, False, True)
        if selectionHandle:
            self._clearSel()

    def _pressRight(self, selectionHandle = True):
        if self._position.col < len(self._lines[self._position.row]):
            canvCol = self._canvCol(self._position)
            width = self._width()
            if (canvCol+1) < width:
                self._position.col += 1
                output = self._writer.write(CEditor.Key("", ["Right"]))
                self._output(output, True)
            else:
                self._position.col += 1
                canvOffset = CEditor.Position(1, -(width-1))
                self._moveScreenPostion(canvOffset, False, True)
        if selectionHandle:
            self._clearSel()

    def _pressBackspace(self):
        if self._position.row == 0 and self._position.col == 0:
            return
        if self._position.col != 0:
            self.setPosition(CEditor.Position(self._position.row, self._position.col-1), True)
            self._draw(self._position, True, True)
            leftText                        = self._lines[self._position.row][:self._position.col]
            rightText                       = self._lines[self._position.row][self._position.col+1:]
            self._lines[self._position.row] = leftText + rightText
        else:
            self.setPosition(CEditor.Position(self._position.row-1, 999999999), True)
            self._draw(self._position, True)
            self._lines[self._position.row] += self._lines[self._position.row+1]
            del self._lines[self._position.row+1]
        self._draw(self._position, False, True)
        self._clearSel()


    def _pressDel(self):
        if self._selection[0] is None:
            self._pressDelMove()
        else:
            ls = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]
            rs = self._selection[1] if self._selection[0].less(self._selection[1]) else self._selection[0]

            self.setPosition(ls)

            self._draw(self._position, True)

            if len(self._lines[rs.row]) != rs.col:
                rightRow = rs.row
                resstr = self._lines[ls.row][:ls.col]
                resstr += self._lines[rs.row][rs.col+1:]
            else:
                rightRow = rs.row + 1
                resstr = self._lines[ls.row][:ls.col]
                resstr +=  self._lines[rs.row+1]if rs.row+1 < len(self._lines) else ""


            self._lines[ls.row] = resstr


            if ls.row < rightRow:
                del self._lines[ls.row+1:rightRow+1]

            self._selection = [None, None]

            self._draw(self._position, False, True)


    def _pressDelMove(self):
        if self._position.row == len(self._lines) - 1 and self._position.col == len(self._lines[-1]):
            return
        if self._position.col != len(self._lines[self._position.row]):
            self._draw(self._position, True, True)
            leftText                        = self._lines[self._position.row][:self._position.col]
            rightText                       = self._lines[self._position.row][self._position.col+1:]
            self._lines[self._position.row] = leftText + rightText
        else:
            self._draw(self._position, True)
            self._lines[self._position.row] += self._lines[self._position.row+1]
            del self._lines[self._position.row+1]
        self._draw(self._position, False, True)

    def _canvSubrow(self, position, includeMultilinePrefix = False):
        if position.row != 0:
            return position.col // self._width()
        else:
            if includeMultilinePrefix:
                canvStartCol = self._outputCol(CEditor.Position(0,0))
            else:
                canvStartCol = self._canvCol(CEditor.Position(0,0))
            return (canvStartCol + position.col) // self._width()

    def _pressUp(self, selectionHandle = True):
        canvPos      = self.toCanvPosition(self._position)
        origCanvPos  = CEditor.Position(canvPos.row, canvPos.col)
        canvPos.row -= 1
        position     = self.fromCanvPosition(canvPos)
        newCanvPos   = self.toCanvPosition(position)
        if origCanvPos.row != newCanvPos.row:
            self.setPosition(position, True, position.row == 0)
        if selectionHandle:
            self._clearSel()

    def _pressDown(self, selectionHandle = True):
        canvPos      = self.toCanvPosition(self._position)
        origCanvPos  = CEditor.Position(canvPos.row, canvPos.col)
        canvPos.row += 1
        position     = self.fromCanvPosition(canvPos)
        newCanvPos   = self.toCanvPosition(position)
        if origCanvPos.row != newCanvPos.row:
            self.setPosition(position, True, position.row == 0)
        if selectionHandle:
            self._clearSel()

    def _pressHome(self):
        self.setPosition(CEditor.Position(self._position.row, 0), True)
        self._clearSel()

    def _pressEnd(self):
        self.setPosition(CEditor.Position(self._position.row, len(self._lines[self._position.row])), True)
        self._clearSel()

    def _clearSel(self):
        if self._selection[0] is None:
            return;
        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]
        currentPosition       = CEditor.Position(self._position.row, self._position.col)
        self._selection       = [None, None]

        self.setPosition(redrawPosition)
        self._draw(self._position, False, True)

        self.setPosition(currentPosition, True)

    def _pressSelLeft(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._pressLeft(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        currentPosition = CEditor.Position(self._position.row, self._position.col)
        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self.setPosition(redrawPosition)
        self._draw(self._position, False, True)

        self.setPosition(currentPosition, True)

    def _pressSelRight(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self._pressRight(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        currentPosition = CEditor.Position(self._position.row, self._position.col)

        self.setPosition(redrawPosition)
        self._draw(self._position, False, True)

        self.setPosition(currentPosition, True)

    def _pressSelUp(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._pressUp(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        currentPosition = CEditor.Position(self._position.row, self._position.col)

        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self.setPosition(redrawPosition)
        self._draw(self._position, False, True)

        self.setPosition(currentPosition, True)

    def _pressSelDown(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self._pressDown(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        currentPosition = CEditor.Position(self._position.row, self._position.col)

        self.setPosition(redrawPosition)
        self._draw(self._position, False, True)

        self.setPosition(currentPosition, True)


    def _pressUpFast(self):
        width       = self._width()
        canvCol     = self._canvCol(self._position)
        outputCol   = self._outputCol(self._position)
        subrow      = self._canvSubrow(self._position)
        newPosition = CEditor.Position()
        if self._position.row == 0:
            if subrow == 0:
                return
            if subrow == 1:
                newPosition.col = self._position.col - width if self._position.col >= width else 0
            else:
                newPosition.col = self._position.col - width
            newPosition.row = self._position.row
        else:
            if subrow != 0:
                newPosition.col = self._position.col - width if self._position.col >= width else 0
                newPosition.row = self._position.row
            else:
                newPosition.row  = self._position.row - 1
                newPosition.col  = len(self._lines[newPosition.row])
                newCanvCol       = self._canvCol(newPosition)
                newPosition.col -= max(newCanvCol - canvCol, 0)
        self.setPosition(newPosition, True, True)

    def _output(self, output, flush = False):
        if len(output):
            outputData = CEditor.OutputData(output)
            if self._options.onOutputData:
                self._options.onOutputData(self, outputData)
            sys.stdout.write(outputData.data)
        if flush:
            sys.stdout.flush()

import pyautogui
import threading
import time


class OutStreamTester:
    def __init__(self):
        self.buffer = [""]
        self.pos    = CEditor.Position()
        self.width  = int(os.get_terminal_size().columns)


    def press(self, key):
        if len(key.ckeys) == 0:
            if len(self.buffer[self.pos.row]) == self.width:
                self.pos.row += 1
                self.pos.col = 0
                self.buffer.insert(self.pos.row, key.key)
            else:
                self.buffer[self.pos.row] = self.buffer[self.pos.row][:self.pos.col] +  key.key + self.buffer[self.pos.row][self.pos.col:]
                self.pos.col += 1
        elif key.ckeys == ["Left"]:
            self.pressLeft()
        elif key.ckeys == ["Right"]:
            self.pressRight()

    def pressLeft(self):
        if self.pos.col:
            self.pos.col -= 1

    def pressRight(self):
        if self.pos.col < len(self.buffer[self.pos.row]):
            self.pos.col += 1

class CEditorTester:
    def __init__(self):
        self.output         = [""]
        self.result         = ""
        self.width          = 0
        self.screenWeight   = 80
        self.screenHeight   = 24
        self.pressInteval   = 0.1
        self.editor         = CEditor()
        self.screen         = None
        self.stream         = None

        self.realOutput    = ""


    def run(self, inputContent, reset = True):
        outStreamTester = OutStreamTester()

        if reset:
            self.realOutput      = ""

        self.screen = pyte.Screen(self.screenWeight, self.screenHeight)
        self.stream = pyte.Stream(self.screen)

        def simulate_typing():
            self.write(inputContent)

        def onKey(editor, key):
            if key.isKeys(["`"]):
                editor.stop()
            else:
                outStreamTester.press(key)

        def onOutputData(editor, outputData):
            self.realOutput += outputData.data

        options = self.editor.options()
        options.width           = self.width
        options.onKey           = onKey
        options.onOutputData    = onOutputData
        self.editor.options(options)

        threading.Thread(target=simulate_typing).start()
        self.result     = self.editor.read(reset)
        self.output     = outStreamTester.buffer

        self.output     = ""

        formatted_output = self.realOutput.replace("\r\n", "\n").replace("\n", "\r\n")
        self.stream.feed(formatted_output)
        for i in range(0, self.screenHeight):
            self.output += self.screen.display[i].rstrip() + "\n"
        self.output = self.output.rstrip()


    def write(self, inputContent):
        interval = self.pressInteval
        pattern = r"<([^>]+)>"
        lastIndex = 0

        for match in re.finditer(pattern, inputContent):
            textBefore = inputContent[lastIndex:match.start()]
            if textBefore:
                pyautogui.write(textBefore, interval=interval)

            tagContent = match.group(1)
            pyautogui.press(tagContent)

            lastIndex = match.end()

        remainingText = inputContent[lastIndex:]
        if remainingText:
            pyautogui.write(remainingText, interval=interval)



class TestCEditor(unittest.TestCase):

    def setUp(self):
        self.leftKeyCode = "";

    def test_editor_000_fromCanvPosition_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456`")

        srcPos  = CEditor.Position(0, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(0, 1)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(0, 2)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(0, 3)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 2)
        canvPos = et.editor.toCanvPosition(CEditor.Position(0, 6))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(0, -3)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(0, -1))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(-1, -3)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, -2))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(-1, 0)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, 0))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(1, -1)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 1)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(1, -1))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(1, 0)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(1, 1)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 4)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(1, 2)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 5)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(1, 3)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 5)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 1)
        self.assertEqual(canvPos.col, 2)
        canvPos = et.editor.toCanvPosition(CEditor.Position(0, 7))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)


        srcPos  = CEditor.Position(2, 0)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(2, 1)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(1, 7))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(3, 0)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(3, 0))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(3, 1)
        pos = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)
        canvPos = et.editor.toCanvPosition(CEditor.Position(3, 8))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)


    def test_editor_000_fromCanvPosition_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234567`")

        srcPos  = CEditor.Position(2, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 7)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 7)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 1)

        srcPos  = CEditor.Position(3, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 7)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 1)

        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, -3))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(9, 99))
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 1)

    def test_editor_000_fromCanvPosition_003(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabc`")

        srcPos  = CEditor.Position(2, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(2, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 2)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(3, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 2)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 3)
        self.assertEqual(canvPos.col, 2)
        canvPos = et.editor.toCanvPosition(CEditor.Position(1, 4))
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(4, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(4, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(4, -1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(9999, 99999)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, -1))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(99, 99))
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 0)


    def test_editor_000_fromCanvPosition_004(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabcdef`")

        srcPos  = CEditor.Position(0, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(0, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(3, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 99)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 3)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(4, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(5, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(5, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 5)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, 0))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(9, 99))
        self.assertEqual(canvPos.row, 5)
        self.assertEqual(canvPos.col, 0)


    def test_editor_000_fromCanvPosition_005(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabcdef\n123`")

        srcPos  = CEditor.Position(0, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(0, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(3, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 99)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 3)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(4, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(5, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(5, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 6)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 5)
        self.assertEqual(canvPos.col, 0)

        srcPos  = CEditor.Position(6, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(6, 2)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(6, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 6)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(7, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(7, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 7)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, -3))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(9, 99))
        self.assertEqual(canvPos.row, 7)
        self.assertEqual(canvPos.col, 0)


    def test_editor_000_fromCanvPosition_006(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("12345\nabcde\n12`")

        srcPos  = CEditor.Position(0, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 0)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(0, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(1, 99)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 0)
        self.assertEqual(pos.col, 5)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 1)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(2, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(2, 99)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(3, 0)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 3)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 2)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 5)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(3, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 5)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, 2)

        srcPos  = CEditor.Position(4, 1)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 1)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(4, 2)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, srcPos.col)

        srcPos  = CEditor.Position(4, 3)
        pos     = et.editor.fromCanvPosition(srcPos)
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, srcPos.row)
        self.assertEqual(canvPos.col, 2)

        pos     = et.editor.fromCanvPosition(CEditor.Position(5, 3))
        self.assertEqual(pos.row, 2)
        self.assertEqual(pos.col, 2)
        canvPos = et.editor.toCanvPosition(pos)
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 2)

        canvPos = et.editor.toCanvPosition(CEditor.Position(-1, -3))
        self.assertEqual(canvPos.row, 0)
        self.assertEqual(canvPos.col, 0)

        canvPos = et.editor.toCanvPosition(CEditor.Position(9, 99))
        self.assertEqual(canvPos.row, 4)
        self.assertEqual(canvPos.col, 2)

    def test_editor_002_pref_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 5
        options = et.editor.options()
        options.prefix = "Ent:"
        et.editor.options(options)
        et.run("123456`")
        self.assertEqual(et.result, "123456")
        self.assertEqual(et.output, "Ent:1\n23456")



    def test_editor_002_setPosition_back_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.realOutput = "a\n"
        et.run("123`", False)
        et.editor.setPosition(CEditor.Position(0, 2), True)
        et.editor.setPosition(CEditor.Position(0, 0), True)
        et.run("_`", False)
        self.assertEqual(et.result, "_123")
        self.assertEqual(et.output, "a\n_12\n3")

    def test_editor_002_setPosition_back_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234`")
        et.editor.setPosition(CEditor.Position(0, 0))
        et.run("_`", False)
        self.assertEqual(et.result, "_1234")
        self.assertEqual(et.output, "_12\n34")

    def test_editor_002_setPosition_back_003(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234`", False)
        self.assertEqual(et.editor.getPosition().row, 0)
        self.assertEqual(et.editor.getPosition().col, 4)
        et.editor.setPosition(CEditor.Position(0, 2), True)
        self.assertEqual(et.editor.getPosition().row, 0)
        self.assertEqual(et.editor.getPosition().col, 2)
        et.run("_`", False)
        self.assertEqual(et.result, "12_34")
        self.assertEqual(et.output, "12_\n34")

    def test_editor_002_setPosition_front_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.realOutput = "a\n"
        et.run("123`", False)
        et.editor.setPosition(CEditor.Position(0, 0), True)
        et.editor.setPosition(CEditor.Position(0, 1), True)
        et.run("_`", False)
        self.assertEqual(et.result, "1_23")
        self.assertEqual(et.output, "a\n1_2\n3")


    def test_editor_002_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.run("Hi`")
        self.assertEqual(et.result, "Hi")
        self.assertEqual(et.output, "Hi")

    def test_editor_002_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.run("Hi<left>a`")
        self.assertEqual(et.result, "Hai")
        self.assertEqual(et.output, "Hai")

    def test_editor_002_003(self):
        print("\nRun:")
        et = CEditorTester()
        et.run("Hi<left><left><left><left><left>a`")
        self.assertEqual(et.result, "aHi")
        self.assertEqual(et.output, "aHi")

    def test_editor__split_lines_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456789`")
        self.assertEqual(et.result, "123456789")
        self.assertEqual(et.output, "123\n456\n789")

    def test_editor__split_lines_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234<left>5`")
        self.assertEqual(et.result, "12354")
        self.assertEqual(et.output, "123\n54")

    def test_editor__split_lines_003(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234<left>5<right>6`")
        self.assertEqual(et.result, "123546")
        self.assertEqual(et.output, "123\n546")

    def test_editor__split_lines_004(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234<left>5<right><right><right><right>6`")
        self.assertEqual(et.result, "123546")
        self.assertEqual(et.output, "123\n546")

    def test_editor__split_lines_005(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<left><left><left>a`")
        self.assertEqual(et.result, "123a456")
        self.assertEqual(et.output, "123\na45\n6")

    def test_editor__new_line_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\n`")
        self.assertEqual(et.result, "123456\n")
        self.assertEqual(et.output, "123\n456")

    def test_editor__new_line_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<left>\n`")
        self.assertEqual(et.result, "12345\n6")
        self.assertEqual(et.output, "123\n45\n6")

    def test_editor__new_line_003(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<left><left>\n`")
        self.assertEqual(et.result, "1234\n56")
        self.assertEqual(et.output, "123\n4\n56")

    def test_editor__new_line_004(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<left><left><left>\n`")
        self.assertEqual(et.result, "123\n456")
        self.assertEqual(et.output, "123\n\n456")

    def test_editor__new_line_005(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<left><left><left><left>\n`")
        self.assertEqual(et.result, "12\n3456")
        self.assertEqual(et.output, "12\n345\n6")


    def test_editor__up_key_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("12345<up>_`")
        self.assertEqual(et.result, "12_345")
        self.assertEqual(et.output, "12_\n345")

    def test_editor__up_key_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<up>_`")
        self.assertEqual(et.result, "123_456")
        self.assertEqual(et.output, "123\n_45\n6")

    def test_editor__up_key_with_new_line_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabcde<up>_`")
        self.assertEqual(et.result, "123456\nab_cde")
        self.assertEqual(et.output, "123\n456\n\nab_\ncde")

    def test_editor__up_key_with_new_line_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabcde<up><up>_`")
        self.assertEqual(et.result, "123456_\nabcde")
        self.assertEqual(et.output, "123\n456\n_\nabc\nde")



    def test_editor__down_key_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("12345<left><left><left><left><down>_`")
        self.assertEqual(et.result, "1234_5")
        self.assertEqual(et.output, "123\n4_5")

    def test_editor__down_key_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456<up><up><down>_`")
        self.assertEqual(et.result, "123_456")
        self.assertEqual(et.output, "123\n_45\n6")

    def test_editor__down_key_with_new_line_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabcde<up><up><down>_`")
        self.assertEqual(et.result, "123456\n_abcde")
        self.assertEqual(et.output, "123\n456\n\n_ab\ncde")

    def test_editor__down_key_with_new_line_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("123456\nabcde<up><up><up><down>_`")
        self.assertEqual(et.result, "123456_\nabcde")
        self.assertEqual(et.output, "123\n456\n_\nabc\nde")




if __name__ == '__main__':
    unittest.main()
