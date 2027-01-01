#!/usr/bin/env python3
import copy
import sys
import os
import re
import datetime
import pyte
import pyperclip
import time
from enum import Enum, auto

import traceback

from .ceditor_base import CEditorBase

WIN_CMD_MODE = os.name == "nt"

if WIN_CMD_MODE:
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
        self._actualHeight          = self._canvHeight()
        self._lastChangeWidthTime   = None
        self._lastChangeWidthValue  = None
        self._lastChangeHeightValue = None
        self._selection             = [None, None]
        self._lastSelection         = [None, None]
        self._run                   = False
        self._lines                 = [""]
        self._scroll                = None
        self._reset()

    def graySection(self):
        return self._writer.graySection()

    def stop(self):
        self._stop = True

    def read(self, reset = True, test=False):
        readSession = CEditor.ReaderSession(self)
        with readSession:
            options = self._options.clone()

            if reset:
                self._reset()
                self._clearSel()
                self._redrawWithScroll(None, None, None, None, True, True)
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

                    if len(key.key) and len(key.ckeys) == 0:
                        self._pressChar(key)
                    elif len(key.ckeys):
                        self._pressCtl(key)

                    if options.onKeyAfter:
                        options.onKeyAfter(self, key)

                    if self._stop:
                        break

            if reset and self._options.exitMode == CEditor.ExitMode.NEW_LINE:
                self._setPosition(CEditor.Position( len(self._lines), len(self._lines[-1])))
                self._writer.writeKey(CEditor.Key("", ["Enter"]), True)

        if reset and self._options.exitMode == CEditor.ExitMode.CLEAR:
            originLines    = self._lines
            originPosition = CEditor.Position(self._position.row, self._position.col)
            originPrefix   = self._options.prefix
            with readSession:
                options = self._options.clone()
                options.prefix = ""
                self._redrawWithScroll(options, [""], None, None, False, True)
            self._lines          = originLines
            self._options.prefix = originPrefix
            self._position       = originPosition

        return "\n".join(self._lines)

    def content(self, content = None):
        if content is not None:
            content = content.replace("\r\n", "\n")
            lines   = content.split("\n")
            if self._run:
                self._redrawWithScroll(None, lines, None, True, False, True)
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
                self._redrawWithScroll(None, lines, None, True, False, True)
            else:
                self._lines = lines
        return self._lines.copy()

    def redrawFromCurrentCursor(self):
        self._position.row = 0
        self._position.col = 0
        self._update()


    def options(self, options = None):
        if options is not None:
            options = options.clone()
            if self._run:
                self._redrawWithScroll(options, None, None, True, False, True)
            else:
                self._options = options
        return self._options.clone()


    def updateWidth(self):
        newWidth = self._canvWidth()
        newHeght = self._canvHeight()
        if newWidth == self._width() and newHeght == self._canvHeight():
            return

        curTime = time.monotonic()

        if self._lastChangeWidthTime is None or self._lastChangeWidthValue != newWidth or self._lastChangeHeightValue != newHeght:
            self._lastChangeWidthTime = curTime
            self._lastChangeWidthValue = newWidth
            self._lastChangeHeightValue = newHeght
            return

        if (curTime - self._lastChangeWidthTime) < 0.3:
            return

        self._lastChangeWidthTime   = None
        self._lastChangeWidthValue  = None
        self._lastChangeHeightValue = None

        # Set new width so the redraw correctly calculates current line wraps
        self._actualWidth           = newWidth

        # Move position to the beginning since some terminals shift the cursor on resize
        self._writer.write("\r")
        self._position.col = 0;

        # If this is the first line, place the cursor on the first character after the prefix
        if self._position.row == 0:
            startPos     = CEditor.Position()
            startPos.row = self._canvSubrow(self._position, True)
            startPos.col = self._canvCol(self._position)
            self._moveScreenPostion(startPos)

        if self._scroll is not None:
            # Save current state
            lines    = self._lines.copy()
            position = self._position
            options  = self._options.clone()

            # Fully clear the visible area
            clearOptions = self._options.clone()
            clearOptions.prefix = ""
            self._redrawWithScroll(clearOptions, [""], CEditor.Position(), True, False, True, True)

            self._writer.write("\n")
            self._writer.write("            ^^^^^^^^  END SCROLL MODE  ^^^^^^^^")
            self._writer.write("\n")

            self._writer.clear()

            self._scroll       = None
            self._actualHeight = newHeght

            self._redrawWithScroll(options, lines, position, True, True, True, True)
        else:
            self._actualHeight = newHeght
            self._redrawWithScroll(None, None, None, True, False, True, True)


    def _update(self, options = None, lines = None, position = None, screenWidth = None, isStart = False, scroll = None, height = None):
        originPosition  = self._position.clone()
        originLines     = self._lines;
        originPrefix    = self._options.prefix
        originScroll    = self._scroll
        originSelection = copy.deepcopy(self._selection)

        height          = height if height is not None else self._height()

        fullLines            = originPrefix.split("\n")
        prefixPosition       = CEditor.Position(len(fullLines) - 1, len(fullLines[-1]))
        fullLines[-1]       += originLines[0]
        if len(self._lines) > 0:
            fullLines += originLines[1:]
        self._options.prefix = ""
        self._lines          = fullLines

        if self._selection[0] is not None:
            if self._selection[0].row == 0:
                self._selection[0].col += prefixPosition.col
            if self._selection[1].row == 0:
                self._selection[1].col += prefixPosition.col
            self._selection[0].row += prefixPosition.row
            self._selection[1].row += prefixPosition.row

        self._position = originPosition.clone()
        if originPosition.row == 0:
            self._position.col += prefixPosition.col
        if screenWidth != None:
            if self._isResizeStripLineMode() and self._position.col > screenWidth-1:
                self._position.col = 0
                self._writer.write("\r")
        self._position.row += prefixPosition.row

        if not isStart:
            if originScroll is None and scroll is None:
                clearPosition = CEditor.Position(0, 0)
                self._setPosition(clearPosition)
                self._draw(clearPosition, True)
            elif originScroll is not None:
                clearPosition           = self.fromCanvPosition(CEditor.Position(originScroll, 0))
                clearEndCanvPosition    = CEditor.Position(originScroll + height, 0)
                clearEndPosition        = self.fromCanvPosition(clearEndCanvPosition)
                self._setPosition(clearPosition)
                self._draw(clearPosition, True, False, clearEndPosition)

            if originScroll == None:
                drawPosition = CEditor.Position(0, 0)
            else:
                drawPosition = self.fromCanvPosition(CEditor.Position(originScroll, 0))

            self._setPosition(drawPosition)

        newScroll = scroll if scroll is not None else originScroll

        if newScroll == None:
            drawPosition = CEditor.Position(0, 0)
        else:
            drawPosition = self.fromCanvPosition(CEditor.Position(newScroll, 0))

        if lines is not None or (options is not None and options.prefix != originPrefix):
            if lines is not None:
                originLines = lines
            if options is not None and options.prefix != originPrefix:
                originPrefix = options.prefix

            fullLines            = originPrefix.split("\n")
            prefixPosition       = CEditor.Position(len(fullLines) - 1, len(fullLines[-1]))
            fullLines[-1]       += originLines[0]
            if len(self._lines) > 0:
                fullLines += originLines[1:]
            self._options.prefix = ""
            self._lines          = fullLines

            drawPosition = self._safePosition(drawPosition)


        endDrawPosition = None
        if height != None:
            endDrawCanvPosition = self.toCanvPosition(drawPosition)
            endDrawCanvPosition.row += height
            endDrawCanvPosition.col  = 0
            endDrawPosition = self.fromCanvPosition(endDrawCanvPosition)

        self._position = drawPosition
        self._draw(self._position, False, False, endDrawPosition)


        newScrollPosition = CEditor.Position(newScroll if newScroll is not None else 0, 0)
        if newScroll is None or newScrollPosition.less(prefixPosition):
            self._setPosition(prefixPosition)
            self._position = CEditor.Position()
            if newScroll is not None:
                self._scroll   = newScroll
        else:
            self._setPosition(newScrollPosition, True)
            self._position.row  = newScroll - prefixPosition.row
            self._position.col  = 0
            self._scroll        = newScroll


        self._options.prefix = originPrefix
        self._lines = originLines
        self._selection = originSelection
        if position is None:
            originPosition = self._safePosition(originPosition)
        else:
            originPosition = self._safePosition(position)

        self._setPosition(originPosition, True)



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

    def _canvHeight(self):
        return int(os.get_terminal_size().lines)

    def _height(self):
        return self._actualHeight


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

    def _isHeightOverflow(self):
        position = CEditor.Position(len(self._lines)-1, len(self._lines[-1]))
        canvPosition = self.toCanvPosition(position, True)
        return canvPosition.row >= self._height()

    def _reset(self):
        self._stop     = False
        self._position = CEditor.Position()

    def _isAutoFillMode(self):
        return self._options.width == 0

    def _draw(self, position, clear, flush = False, endPosition = None, test = False):
        width                 = self._width()
        currentPosition       = CEditor.Position(position.row, position.col)
        resultOffsetPosition = CEditor.Position(0, self._canvCol(position))
        for row in range(position.row, len(self._lines)):
            if endPosition is not None:
                if not CEditor.Position(row, 0).less(endPosition):
                    break

            currentPosition.row = row
            currentPosition.col = position.col if row == position.row else 0


            if clear and self._isAutoFillMode():
                if row != position.row:
                    movePosition = CEditor.Position(1, -resultOffsetPosition.col)
                    self._moveScreenPostion(movePosition)
                    resultOffsetPosition.row += 1
                    resultOffsetPosition.col = 0

                lineLength   = len(self._lines[row]) - currentPosition.col
                offsetCol    = self._canvCol(currentPosition)
                outputLength = lineLength + offsetCol

                self._writer.clearLine()

                currentPosition.col += width - (currentPosition.col % width)
                for line in range(0, outputLength // width):
                    if endPosition is not None:
                        if not currentPosition.less(endPosition):
                            break

                    movePosition = CEditor.Position(1, -resultOffsetPosition.col)
                    self._moveScreenPostion(movePosition)
                    resultOffsetPosition.row += 1
                    resultOffsetPosition.col = 0
                    self._writer.clearLine()
                    currentPosition.col += width

                continue


            if row != position.row:
                offsetCol    = self._canvCol( CEditor.Position(currentPosition.row-1, len(self._lines[currentPosition.row-1])) )
                movePosition = CEditor.Position(1, -offsetCol)
                self._moveScreenPostion(movePosition)
                resultOffsetPosition.row += 1
                resultOffsetPosition.col = 0


            startCol = currentPosition.col
            for col in range(currentPosition.col, len(self._lines[row])):
                if endPosition is not None:
                    if not CEditor.Position(row, col).less(endPosition):
                        break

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

                if endPosition is not None:
                    if not CEditor.Position(row, col+1).less(endPosition):
                        break


                nextPosition = CEditor.Position(currentPosition.row, currentPosition.col+1)
                canvCol = self._canvCol(nextPosition)
                outputCol = self._outputCol(nextPosition)
                if outputCol != 0 and canvCol == 0:
                    resultOffsetPosition.row += 1
                    resultOffsetPosition.col = 0
                    if not self._isAutoFillMode():
                        movePosition = CEditor.Position(1, -width)
                        self._moveScreenPostion(movePosition)
                    else:
                        self._writer.write(" ")
                        movePosition = CEditor.Position(0, -1)
                        self._moveScreenPostion(movePosition)

        screenOffset     = CEditor.Position()
        screenOffset.row = -resultOffsetPosition.row
        screenOffset.col = -resultOffsetPosition.col + self._canvCol(position)
        self._moveScreenPostion(screenOffset)

        if flush:
            self._writer.flush()

    def getPosition(self):
        return CEditor.Position(self._position.row, self._position.col)

    def toCanvPosition(self, position, includeAllPrefix = False):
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
            canvPosition.row += self._canvSubrow( CEditor.Position(row, len(self._lines[row])), True, includeAllPrefix)
            canvPosition.row += 1
        canvPosition.row += self._canvSubrow( CEditor.Position(position.row, position.col), True, includeAllPrefix)
        canvPosition.col  = self._canvCol( CEditor.Position(position.row, position.col) )
        return canvPosition

    def fromCanvPosition(self, canvPosition, includeAllPrefix = False):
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
            subrows = self._canvSubrow( CEditor.Position(currentRow, len(self._lines[currentRow])), True, includeAllPrefix)
            if currentCanvRow + subrows + 1 > canvPosition.row:
                break
            currentCanvRow += subrows
            currentCanvRow += 1

        currentOutputPrefix = self._outputCol( CEditor.Position(currentRow, 0) )
        currentCanvRow     += self._canvSubrow( CEditor.Position(currentRow, 0), True, includeAllPrefix)
        currentCanvCol     += currentOutputPrefix % width
        if currentCanvRow > canvPosition.row:
            return CEditor.Position(0, 0)

        canvRowOffset = canvPosition.row - currentCanvRow
        if canvRowOffset != 0:
            lineSubRow = self._canvSubrow( CEditor.Position(currentRow, len(self._lines[currentRow])), True, includeAllPrefix)
            if canvRowOffset > lineSubRow:
                return CEditor.Position(currentRow, len(self._lines[currentRow]))

        currentCol = (canvRowOffset * width) - currentCanvCol + canvPosition.col
        currentCol = min(currentCol, len(self._lines[currentRow]))
        currentCol = max(currentCol, 0)
        return CEditor.Position(currentRow, currentCol)

    def position(self, position = None):
        if position is not None:
            self._setPosition(position, True)
        return CEditor.Position(self._position.row, self._position.col)

    def _setPosition(self, position, flush = False, test = False):
        position       = self._safePosition(position)
        self._position = self._safePosition(self._position)

        direct             = position.row > self._position.row or (position.row == self._position.row and position.col >=  self._position.col)
        if direct:
            self._setPositionFront(position, test)
        else:
            self._setPositionBack(position, test)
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

 

    def _setPositionFront(self, position, test):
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

    def _setPositionBack(self, position, test):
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


    def _moveScreenPostion(self, offset, flush = False):
        if offset.row >= 0:
            for i in range(offset.row):
                self._writer.writeKey(CEditor.Key("", ["Down"]))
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


    def _pressCtl(self, key):
        if key.ckeys == ["Left"]:
            self._pressLeft()
        elif key.ckeys == ["Right"]:
            self._pressRight()
        elif key.ckeys == ["Up"]:
            self._pressUp()
        elif key.ckeys == ["Down"]:
            self._pressDown()
        elif key.ckeys == ["Enter"]:
            self._pressEnter()
        elif key.ckeys == ["Backspace"]:
            self._pressBackspace()
        elif key.ckeys == ["Del"]:
            self._pressDel()
        elif key.isKeys(["Shift", "Home"]):
            self._pressSelHome()
        elif key.isKeys(["Shift", "End"]):
            self._pressSelEnd()
        elif key.ckeys == ["Home"] or key.isKeys(["Ctrl", "Home"]) or key.isKeys(["Alt", "Home"]) :
            self._pressHome()
        elif key.ckeys == ["End"] or key.isKeys(["Ctrl", "End"]) or key.isKeys(["Alt", "End"]):
            self._pressEnd()
        elif key.isKeys(["Ctrl", "y"]) or key.isKeys(["Alt", "y"]) or key.isKeys(["Ctrl", "Ins"]):
            self._copySelection()
        elif key.isKeys(["Shift", "Right"]):
            self._pressSelRight()
        elif key.isKeys(["Shift", "Left"]):
            self._pressSelLeft()
        elif key.isKeys(["Shift", "Up"]):
            self._pressSelUp()
        elif key.isKeys(["Shift", "Down"]):
            self._pressSelDown()


    class EnvSwitcher:
        def __init__(self, editor, lines = None, prefix = None, restore = True):
            self._editor = editor
            self._lines = lines
            self._prefix = prefix
            self._restore = restore
        def __enter__(self):
            if self._lines is not None:
                self._originLines = self._editor._lines
                self._editor._lines = self._lines
            if self._prefix is not None:
                self._originPrefix = self._editor._options.prefix
                self._editor._options.prefix = self._prefix
        def __exit__(self, exc_type, exc_val, exc_tb):
            if not self._restore:
                return
            if self._lines is not None:
                self._editor._lines = self._originLines
            if self._prefix is not None:
                self._editor._options.prefix = self._originPrefix

    def _redrawWithScroll(self, options, lines, newPosition, moveScroll, isStart, flush = False, forceRedraw = False, newWidth = None, newHeight = None):
        envSwitcher     = CEditor.EnvSwitcher(self, lines, options.prefix if options is not None else None)
        height          = self._height()

        NEW_SCROLL      = 1
        SCROLL          = 2
        WITHOUT_SCROLL  = 3

        mode            = WITHOUT_SCROLL

        newFullPrefixCanvPosition   = None
        newFullCanvPosition         = None
        newFullEndCanvPosition      = None
        fullEndCanvPosition         = None

        if lines == None:
            lines = self._lines

        if newPosition == None:
            newPosition = self._position.clone()


        def calcNewScroll():
            class Result:
                def __init__(self):
                    self.scroll   = 0
                    self.position = CEditor.Position()

            result = Result()

            currectBeginScrollRow = self._scroll if self._scroll is not None else 0
            currectEndScrollRow   = currectBeginScrollRow + height

            if currectBeginScrollRow >= newFullEndCanvPosition.row:
                currectBeginScrollRow = newFullEndCanvPosition.row - 1
                currectEndScrollRow   = currectBeginScrollRow + height

            if moveScroll:
                if newFullCanvPosition.row <= newFullPrefixCanvPosition.row:
                    result.scroll = 0
                elif newFullCanvPosition.row >= currectEndScrollRow:
                    result.scroll = newFullCanvPosition.row - height + 1
                elif newFullCanvPosition.row < currectBeginScrollRow:
                    result.scroll = newFullCanvPosition.row
                else:
                    result.scroll = currectBeginScrollRow

                result.scroll   = max(result.scroll, 0)
                result.position = newPosition
            else:
                if newFullCanvPosition.row < currectBeginScrollRow:
                    restoreCanvPosition = newFullCanvPosition.clone()
                    restoreCanvPosition.row = currectBeginScrollRow
                    with envSwitcher:
                        restorPosition = self.fromCanvPosition(restoreCanvPosition, True)
                        restorPosition = self._safePosition(restorPosition)
                    result.position = restorPosition
                elif newFullCanvPosition.row >= currectEndScrollRow:
                    restoreCanvPosition = newFullCanvPosition.clone()
                    restoreCanvPosition.row = currectEndScrollRow - 1
                    with envSwitcher:
                        restorPosition = self.fromCanvPosition(restoreCanvPosition, True)
                        restorPosition = self._safePosition(restorPosition)
                    result.position = restorPosition
                else:
                    result.position = newPosition.clone()

            return result


        with envSwitcher:
            newPosition               = self._safePosition(newPosition)
            newFullCanvPosition       = self.toCanvPosition(newPosition, True)
            newFullPrefixCanvPosition = self.toCanvPosition(CEditor.Position(0, 0), True)

            newEndPos               = CEditor.Position(len(self._lines)-1, len(self._lines[-1]))
            newFullEndCanvPosition  = self.toCanvPosition(newEndPos, True)

            isOverflow   = newFullEndCanvPosition.row + 1 >= self._height()

            if self._scroll is None and isOverflow:
                mode = NEW_SCROLL
            elif self._scroll is not None:
                mode = SCROLL

        if mode == NEW_SCROLL:
            endPos              = CEditor.Position(len(self._lines)-1, len(self._lines[-1]))
            fullEndCanvPosition = self.toCanvPosition(endPos, True)

            self._setPosition(endPos)

            self._writer.write("\n")
            self._writer.write("            vvvvvvvv START SCROLL MODE vvvvvvvv")
            self._writer.write("\n")

            newScrollInfo = calcNewScroll()

            self._update(options, lines, newScrollInfo.position, None, True, newScrollInfo.scroll, height)
        elif mode == SCROLL:
            newScrollInfo = calcNewScroll()
            isSelectionNotModify = (
                                        ( self._lastSelection[0] is None and self._selection[0] is None ) or
                                        ( self._lastSelection[0] is not None and
                                          self._selection[0] is not None and
                                          self._lastSelection[0].equal(self._selection[0]) and
                                          self._lastSelection[1].equal(self._selection[1])
                                        )
                                   )
            isSelectionModify = not isSelectionNotModify
            isUpdateMode = (
                               forceRedraw or
                               ( isStart or
                                 self._lines != lines or
                                 (options is not None and options.prefix != self._options.prefix) or
                                 self._scroll != newScrollInfo.scroll or
                                 isSelectionModify
                               )
                           )
            if isUpdateMode:
                self._update(options, lines, newScrollInfo.position, None, isStart, newScrollInfo.scroll, height)
            else:
                self._setPosition(newScrollInfo.position, True)
        else:
            isSelectionNotModify = (
                                        ( self._lastSelection[0] is None and self._selection[0] is None ) or
                                        ( self._lastSelection[0] is not None and
                                          self._selection[0] is not None and
                                          self._lastSelection[0].equal(self._selection[0]) and
                                          self._lastSelection[1].equal(self._selection[1])
                                        )
                                   )
            isSelectionModify = not isSelectionNotModify
            isUpdateMode = (
                               forceRedraw or
                               ( isStart or
                                 self._lines != lines or
                                 (options is not None and options.prefix != self._options.prefix) or
                                 isSelectionModify
                               )
                           )
            if isUpdateMode:
                self._update(options, lines, newPosition, None, isStart, None, height)
            else:
                self._setPosition(newPosition, True)
            """
            startPos = CEditor.Position()
            self._setPosition(startPos)

            self._draw(startPos, True)

            self._lines = lines
            self._draw(startPos, False)

            self._setPosition(newPosition, True)
            """

        self._lastSelection = [None, None]
        if self._selection[0] is not None:
            self._lastSelection[0] = self._selection[0].clone()
            self._lastSelection[1] = self._selection[1].clone()
        #if flush:
        #    self._writer.flush()


    def _pressChar(self, key):
        selectionInfo = self._removeSelection()
        if selectionInfo is not None:
            lines       = selectionInfo[0]
            basePosition = selectionInfo[1]
            self._selection = [None, None]
        else:
            lines       = self._lines.copy()
            basePosition = self._position.clone()

        leftText    = lines[basePosition.row][:basePosition.col]
        rightText   = lines[basePosition.row][basePosition.col:]
        lines[basePosition.row] = leftText + key.key + rightText

        newPos      = basePosition.clone()
        newPos.col += 1

        self._redrawWithScroll(None, lines, newPos, True, False, True)
        self._clearSel()


    def _pressEnter(self):
        selectionInfo = self._removeSelection()
        if selectionInfo is not None:
            lines       = selectionInfo[0]
            basePosition = selectionInfo[1]
            self._selection = [None, None]
        else:
            lines                     = self._lines.copy()
            basePosition              = self._position.clone()

        leftText                  = lines[basePosition.row][:basePosition.col]
        rightText                 = lines[basePosition.row][basePosition.col:]
        lines[basePosition.row]   = leftText
        lines.insert(basePosition.row+1, rightText)

        newPos = basePosition.clone()
        newPos.row += 1
        newPos.col  = 0

        self._redrawWithScroll(None, lines, newPos, True, False, True)
        self._clearSel()


    def _removeSelection(self):
        if self._selection[0] is None:
            return None

        ls = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]
        rs = self._selection[1] if self._selection[0].less(self._selection[1]) else self._selection[0]

        lines = self._lines.copy()
        if len(lines[rs.row]) != rs.col:
            rightRow = rs.row
            resstr = lines[ls.row][:ls.col]
            resstr += lines[rs.row][rs.col+1:]
        else:
            rightRow = rs.row + 1
            resstr = lines[ls.row][:ls.col]
            resstr +=  lines[rs.row+1]if rs.row+1 < len(lines) else ""
        lines[ls.row] = resstr
        if ls.row < rightRow:
            del lines[ls.row+1:rightRow+1]

        return [lines, ls.clone()]


    def _pressLeft(self, selectionHandle = True):
        newPos = self._position.clone()
        if newPos.col:
            newPos.col -= 1
        elif newPos.row:
            newPos.row -= 1
            newPos.col =  len(self._lines[newPos.row])
        else:
            return

        newCanvPos = self.toCanvPosition(newPos)
        canvPos = self.toCanvPosition(self._position)
        if newCanvPos.row == canvPos.row:
            self._setPosition(newPos, True)
        else:
            self._redrawWithScroll(None, None, newPos, True, False, True)

        if selectionHandle:
            self._clearSel()


    def _pressRight(self, selectionHandle = True):
        newPos = self._position.clone()
        if newPos.col < len(self._lines[newPos.row]):
            newPos.col += 1
        elif (newPos.row + 1) < len(self._lines):
            newPos.row += 1
            newPos.col =  0
        else:
            return

        newCanvPos = self.toCanvPosition(newPos)
        canvPos = self.toCanvPosition(self._position)
        if newCanvPos.row == canvPos.row:
            self._setPosition(newPos, True)
        else:
            self._redrawWithScroll(None, None, newPos, True, False, True)

        if selectionHandle:
            self._clearSel()


    def _pressUp(self, selectionHandle = True):
        newCanvPos = self.toCanvPosition(self._position)
        if newCanvPos.row != 0:
            newCanvPos.row -= 1
            newPos = self.fromCanvPosition(newCanvPos)
            self._redrawWithScroll(None, None, newPos, True, False, True)

        if selectionHandle:
            self._clearSel()


    def _pressDown(self, selectionHandle = True):
        endPos     = CEditor.Position(len(self._lines) - 1, len(self._lines[-1]))
        endCanvPos = self.toCanvPosition(endPos)
        newCanvPos = self.toCanvPosition(self._position)
        if newCanvPos.row < endCanvPos.row:
            newCanvPos.row += 1
            newPos = self.fromCanvPosition(newCanvPos)
            self._redrawWithScroll(None, None, newPos, True, False, True)

        if selectionHandle:
            self._clearSel()


    def _pressHome(self, selectionHandle = True):
        self._redrawWithScroll(None, None, CEditor.Position(self._position.row, 0), True, False, True)

        if selectionHandle:
            self._clearSel()


    def _pressEnd(self, selectionHandle = True):
        self._redrawWithScroll(None, None, CEditor.Position(self._position.row, len(self._lines[self._position.row])), True, False, True)

        if selectionHandle:
            self._clearSel()


    def _pressBackspace(self):
        if self._selection[0] is None:
            self._pressBackspaceDefault()
        else:
            self._pressBackspaceSelection()


    def _pressBackspaceDefault(self):
        if self._position.row == 0 and self._position.col == 0:
            return
        if self._position.col != 0:
            lines                     = self._lines.copy()
            leftText                  = lines[self._position.row][:self._position.col-1]
            rightText                 = lines[self._position.row][self._position.col:]
            lines[self._position.row] = leftText + rightText
            newPos                    = self._position.clone()
            newPos.col               -= 1
        else:
            lines                        = self._lines.copy()
            lines[self._position.row-1] += lines[self._position.row]
            del lines[self._position.row]
            newPos                       = CEditor.Position(self._position.row-1, len(self._lines[self._position.row-1]) )

        self._redrawWithScroll(None, lines, newPos, True, False, True)

        self._clearSel()


    def _pressBackspaceSelection(self):
        self._pressDelSelection()

    def _pressDel(self):
        if self._selection[0] is None:
            self._pressDelDefault()
        else:
            self._pressDelSelection()

    def _pressDelDefault(self):
        if self._position.row >= len(self._lines) - 1 and self._position.col >= len(self._lines[-1]):
            return
        if self._position.col != len(self._lines[self._position.row]):
            lines                     = self._lines.copy()
            leftText                  = lines[self._position.row][:self._position.col]
            rightText                 = lines[self._position.row][self._position.col+1:]
            lines[self._position.row] = leftText + rightText
        else:
            lines                      = self._lines.copy()
            lines[self._position.row] += lines[self._position.row+1]
            del lines[self._position.row+1]

        self._redrawWithScroll(None, lines, None, True, False, True)

    def _pressDelSelection(self):
        selectionInfo = self._removeSelection()
        if selectionInfo is None:
            return

        lines       = selectionInfo[0]
        newPosition = selectionInfo[1]
        self._selection = [None, None]

        self._redrawWithScroll(None, lines, newPosition, True, False, True)

    def _copySelection(self):
        text = self._selectedText()
        if len(text) == 0:
            self._clearSel()
            return
        pyperclip.copy(text)
        self._clearSel()

    def _selectedText(self):
        if self._selection[0] is None:
            return ""

        ls = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]
        rs = self._selection[1] if self._selection[0].less(self._selection[1]) else self._selection[0]

        if ls.equal(rs):
            return ""

        lines = []
        for row in range(ls.row, rs.row + 1):
            text  = self._lines[row]
            start = ls.col if row == ls.row else 0
            end   = rs.col+1 if row == rs.row else len(text)
            lines.append(text[start:end])

        return "\n".join(lines)


    def _canvSubrow(self, position, includeMultilinePrefix = False, includeAllPrefix = False):
        if position.row != 0:
            return position.col // self._width()
        else:
            offset = 0
            if includeAllPrefix or includeMultilinePrefix:
                if includeAllPrefix:
                    prefixLines = self._options.prefix.split("\n")
                    for i in range(0, len(prefixLines)-1):
                        offset += len(prefixLines[i]) // self._width()
                        offset += 1
                canvStartCol = self._outputCol(CEditor.Position(0,0))
            else:
                canvStartCol = self._canvCol(CEditor.Position(0,0))
            return ((canvStartCol + position.col) // self._width()) + offset


    def _clearSel(self):
        if self._selection[0] is None:
            return;
        self._selection       = [None, None]
        self._redrawWithScroll(None, None, None, True, False, True)

    def _pressSelLeft(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._pressLeft(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        currentPosition = CEditor.Position(self._position.row, self._position.col)
        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self._setPosition(redrawPosition)
        self._draw(self._position, False, True)

        self._setPosition(currentPosition, True)

    def _pressSelRight(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self._pressRight(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)
        self._redrawWithScroll(None, None, None, True, False, True)

    def _pressSelHome(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._pressHome(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)
        self._redrawWithScroll(None, None, None, True, False, True)

    def _pressSelEnd(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._pressEnd(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)
        self._redrawWithScroll(None, None, None, True, False, True)


    def _pressSelUp(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._pressUp(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)
        self._redrawWithScroll(None, None, None, True, False, True)

    def _pressSelDown(self):
        if self._selection[0] is None:
            self._selection[0] = CEditor.Position(self._position.row, self._position.col)
            self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        redrawPosition = self._selection[0] if self._selection[0].less(self._selection[1]) else self._selection[1]

        self._pressDown(False)

        self._selection[1] = CEditor.Position(self._position.row, self._position.col)

        self._redrawWithScroll(None, None, None, True, False, True)


    def _onOutput(self, output):
        outputData = CEditor.OutputData(output)
        if self._options.onOutputData:
            self._options.onOutputData(self, outputData)

