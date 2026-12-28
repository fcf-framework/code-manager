import unittest
import os
import pyte
import re
import pyautogui
import threading
from . import CEditor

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

        if self.screen == None or reset == True:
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


    """
    def test_editor_002_setPosition_back_001(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.realOutput = "a\n"
        et.run("123`", False)
        et.editor._setPosition(CEditor.Position(0, 2), True)
        et.editor._setPosition(CEditor.Position(0, 0), True)
        et.run("_`", False)
        self.assertEqual(et.result, "_123")
        self.assertEqual(et.output, "a\n_12\n3")

    def test_editor_002_setPosition_back_002(self):
        print("\nRun:")
        et = CEditorTester()
        et.width = 3
        et.run("1234`")
        et.editor._setPosition(CEditor.Position(0, 0))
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
        et.editor._setPosition(CEditor.Position(0, 2), True)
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
        et.editor._setPosition(CEditor.Position(0, 0), True)
        et.editor._setPosition(CEditor.Position(0, 1), True)
        et.run("_`", False)
        self.assertEqual(et.result, "1_23")
        self.assertEqual(et.output, "a\n1_2\n3")
    """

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





