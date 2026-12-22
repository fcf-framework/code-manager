#!/usr/bin/env python3
import copy
import sys
import os
import re
import datetime
import pyte
import time
from enum import Enum, auto

import traceback

from .ceditor_base import CEditorBase

if os.name == "nt":
    from .windows_key_reader import WindowsKeyReader as KeyReader
    from .windows_key_writer import WindowsKeyWriter as KeyWriter
else:
    from .posix_key_reader import PosixKeyReader as KeyReader
    from .posix_key_writer import PosixKeyWriter as KeyWriter

from ..debug import log



class CEditor(CEditorBase):


    class ExitMode(Enum):
        NONE = 0
        CLEAR = 1
        NEW_LINE = 2

    class Options:
        def __init__(self):
            self.frame           = [CEditor.Position(), CEditor.Position()]
            self.enableFrame     = False
            self.firstLinePrefix = ""
            self.onTick          = None
            self.onKey           = None
            self.onKeyAfter      = None
            self.onOutputData    = None
            self.width           = 0
            self.prefix          = ""
            self.exitMode        = CEditor.ExitMode.NEW_LINE

        def clone(self):
            return copy.copy(self)

    class OutputData:
        def __init__(self, data =""):
            self.data = data

    class ReaderSession:
        def __init__(self, editor):
            self.editor = editor
        def __enter__(self):
            self.editor._run = True
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.editor._run = False

    def __init__(self):
        self._options               = CEditor.Options()
        self._writer                = KeyWriter(self._onOutput)
        self._actualWidth           = self._canvWidth()
        self._lastChangeWidthTime   = None
        self._lastChangeWidthValue  = None
        self._selection             = [None, None]
        self._run                   = False
        self._lines                 = [""]
        self._reset()

    def graySection(self):
        return self._writer.graySection()

    def stop(self):
        self._stop = True

    def read(self, reset = True):
        readSession = CEditor.ReaderSession(self)
        with readSession:
            options = self._options.clone()

            if reset:
                self._reset()
                self._clearSel()
                self._update(None, None, None, True)
            self._stop = False
            reader = KeyReader()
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

                    if options.onKeyAfter:
                        options.onKeyAfter(self, key)

                    if self._stop:
                        break

            if reset and self._options.exitMode == CEditor.ExitMode.NEW_LINE:
                self.setPosition(CEditor.Position( len(self._lines), len(self._lines[-1])))
                self._writer.writeKey(CEditor.Key("", ["Enter"]), True)

        if reset and self._options.exitMode == CEditor.ExitMode.CLEAR:
            originLines    = self._lines
            originPosition = CEditor.Position(self._position.row, self._position.col)
            originPrefix   = self._options.prefix
            with readSession:
                options = self._options.clone()
                options.prefix = ""
                self._update(options, [""], None)
            self._lines          = originLines
            self._options.prefix = originPrefix
            self._position       = originPosition



        return "\n".join(self._lines)

    def content(self, content = None):
        if content is not None:
            content = content.replace("\r\n", "\n")
            lines   = content.split("\n")
            if self._run:
                self._update(None, lines, None)
            else:
                self._lines = lines
        return "\n".join(self._lines)

    def lines(self, lines = None):
        if lines is not None:
            lines = lines.copy()
            if len(lines) == 0:
                lines = [""]
            for i in range(0, len(lines)):
                lines[i] = lines[i].replace("\r\n", "\n").replace("\n", " ")
            if self._run:
                self._update(None, lines, None)
            else:
                self._lines = lines
        return self._lines.copy()

    def redrawFromCurrentCursor(self):
        self._position.row = 0
        self._position.col = 0
        self._update(None, None, None, True)


    def options(self, options = None):
        if options is not None:
            options = options.clone()
            if self._run:
                self._update(options, None, None)
            else:
                self._options = options
        return self._options.clone()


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
                if self._isResizeStripLineMode() and self._position.col > screenWidth-1:
                    self._position.col = 0
                    self._writer.write("\r", True)
            self._position.row += prefixPosition.row
        self._lines        = fullLines
        self.setPosition(CEditor.Position(0, 0), True)

        self._writer.clear()

        if options is not None:
            if options.prefix != originPrefix:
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


    def _isResizeStripLineMode(self):
        return self._isKonsole()

    def _isKonsole(self):
        env = os.environ
        return bool(
            env.get("KONSOLE_VERSION")
            or env.get("KONSOLE_DBUS_SERVICE")
            or env.get("KONSOLE_DBUS_WINDOW")
            or env.get("KONSOLE_DBUS_SESSION")
        )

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
        #self._lines    = [""]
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
                    self._writer.write(" ")
                else:
                    issel = False
                    if self._selection[0] is not None:
                        ls = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]
                        rs = self._selection[1] if self._selection[0].less(self._selection[1]) else self._selection[0]
                        issel = (row > ls.row or (row == ls.row and col >=  ls.col)) and \
                                (row < rs.row or (row == rs.row and col <= rs.col))
                    if issel:
                        self._writer.startSelection()
                    self._writer.write(self._lines[row][col])
                    if issel:
                        self._writer.stopSelection()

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
                        self._writer.write(" ")
                        movePosition = CEditor.Position(0, -1)
                        self._moveScreenPostion(movePosition, True)

        screenOffset     = CEditor.Position()
        screenOffset.row = -resultOffsetPosition.row
        screenOffset.col = -resultOffsetPosition.col + self._canvCol(position)
        self._moveScreenPostion(screenOffset, True)

        if flush:
            self._writer.flush()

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

    def position(self, position = None):
        if position is not None:
            self.setPosition(position, True)
        return CEditor.Position(self._position.row, self._position.col)



    def setPosition(self, position, flush = False, test = False):
        position       = self._safePosition(position)
        self._position = self._safePosition(self._position)

        direct             = position.row > self._position.row or (position.row == self._position.row and position.col >=  self._position.col)
        if direct:
            self.setPositionFront(position, test)
        else:
            self.setPositionBack(position, test)
        if flush:
            self._writer.flush()

    def _safePosition(self, position):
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
        return position

 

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
            self._writer.write(key.key)
            self._position.col += 1
            for c in rightText:
                self._writer.write(c)
            for c in rightText:
                self._writer.writeKey(CEditor.Key("", ["Left"]))
            self._writer.flush()
        else:
            self._draw(self._position, True)
            self._lines[self._position.row] = leftText + key.key + rightText
            self._draw(self._position, False)
            self.setPosition(CEditor.Position(self._position.row, self._position.col+1), True)

        self._clearSel()

    def _moveScreenPostion(self, offset, editMode = False, flush = False):
        if offset.row >= 0:
            for i in range(offset.row):
                if  not editMode:
                    self._writer.writeKey(CEditor.Key("", ["Down"]))
                else:
                    self._writer.writeKey(CEditor.Key("", ["Enter"]))
        else:
            for i in range(-offset.row):
                self._writer.writeKey(CEditor.Key("", ["Up"]))

        if offset.col >= 0:
            for i in range(offset.col):
                self._writer.writeKey(CEditor.Key("", ["Right"]))
        else:
            for i in range(-offset.col):
                self._writer.writeKey(CEditor.Key("", ["Left"]))

        if flush:
            self._writer.flush()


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
                self._writer.writeKey(CEditor.Key("", ["Left"]), True)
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
                self._writer.writeKey(CEditor.Key("", ["Right"]), True)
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

    def _onOutput(self, output):
        outputData = CEditor.OutputData(output)
        if self._options.onOutputData:
            self._options.onOutputData(self, outputData)

