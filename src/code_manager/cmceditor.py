from . import ceditor
from .debug import log

class CMCHistoryEditor:
    def __init__(self, objects, history, content, position, title, nextMode):
        self._objects       = objects
        self._prefixSuffix  = objects.output.getDecorLine(f"Input <Alt+Left/Ctrl+Left/Alt+Right/Ctrl+Right    - Source", 0, False, " ", objects.output.lineLength()-3) + ">\n"
        self._prefixSuffix += objects.output.getDecorLine(f"      <Alt+Del/Ctrl+Del                           - Delete", 0, False, " ", objects.output.lineLength()-3) + ">\n"
        self._prefixSuffix += objects.output.getDecorLine(f"      <ESC - Back, Alt+Enter/Alt+Space/Ctrl+Space - Enter", 0, False, " ", objects.output.lineLength()-3) + "> : "
        self._index         = -1
        self._history       = history
        self._originContent = content
        self._emptyMessage  = "Command buffer is empty"
        self._editor        = ceditor.CEditor()
        options             = self._editor.options()
        options.onKey       = self._onKey
        options.exitMode    = ceditor.CEditor.ExitMode.CLEAR
        options.prefix      = ""
        self._editor.options(options)
        self._editor.position(position)
        self._exitKey           = ceditor.CEditor.Key()
        self._nextMode          = None
        self._nextModeValues    = nextMode
        self._title             = title
        self._allowEmptyResult  = True

    def position(self):
        return self._editor.position()

    def content(self):
        if self._index == -1:
            return self._originContent
        else:
            return self._editor.content()

    def exitKey(self):
        return self._exitKey

    def nextMode(self):
        return self._nextMode

    def read(self):
        self._exitKey   = ceditor.CEditor.Key()
        historyList = self._history.getHistory()

        self._index = len(historyList)-1
        content     = historyList[self._index]["content"] if self._index != -1 else self._originContent
        self._editor.content(content)
        options = self._editor.options()
        options.prefix = self._prefix()
        self._editor.options(options)

        self._editor.read(True, True)

        if self._index == -1:
            return self._originContent

        return historyList[self._index]["content"]

    def _onKey(self, editor, key):
        if key.key == "\t":
            key.key = " "

        if key.isKeys(["Alt", "Up"]) or key.isKeys(["Ctrl", "Up"]):
            self._onHistory(True)
            return False

        if key.isKeys(["Alt", "Down"]) or key.isKeys(["Ctrl", "Down"]):
            self._onHistory(False)
            return False

        if key.isKeys(["Alt", "Del"]) or key.isKeys(["Ctrl", "Del"]):
            self._onDel()
            return False

        if key.isKeys(["Alt", "Left"]) or key.isKeys(["Alt", "Right"]) or key.isKeys(["Ctrl", "Left"]) or key.isKeys(["Ctrl", "Right"]):
            self._nextMode = self._nextModeValues
            self._index = -1
            self._editor.stop()
            return False

        if key.isKeys(["Esc"]):
            self._index = -1
            self._editor.stop()
            return False

        if key.isKeys(["Alt", "Enter"]) or key.isKeys(["Alt", " "]) or key.isKeys(["Ctrl", " "]) :
            self._editor.stop()
            return False

        if not key.isKeys(["Left"]) and \
           not key.isKeys(["Right"]) and \
           not key.isKeys(["Up"]) and \
           not key.isKeys(["Down"]) and \
           not key.isKeys(["Home"]) and \
           not key.isKeys(["End"]) \
           :
            return False


    def _onHistory(self, upFlag):
        historyList = self._history.getHistory()

        if len(historyList) == 0:
            return

        if upFlag:
            if self._index == 0:
                return
            self._index -= 1
            self._editor.content( historyList[self._index]["content"] )
            options = self._editor.options()
            options.prefix = self._prefix()
            self._editor.options(options)
        else:
            if self._index + 1 >= len(historyList) :
                self._index = -1
                self._editor.stop()
                return
            self._index += 1
            self._editor.content( historyList[self._index]["content"] )
            options = self._editor.options()
            options.prefix = self._prefix()
            self._editor.options(options)

    def _onDel(self):
        historyList = self._history.getHistory()
        if len(historyList) == 0:
            return
        del historyList[self._index]
        self._history.setHistory(historyList)
        self._history.saveHistory(historyList, False)
        if self._index >= len(historyList):
            self._index = len(historyList) - 1
        options = self._editor.options()
        options.prefix = self._prefix()
        self._editor.options(options)

        content     = historyList[self._index]["content"] if self._index != -1 else self._originContent
        self._editor.content(content)

    def _prefix(self):
        prefix = self._objects.output.getDecorLine() + "\n"
        if self._title != "":
            prefix += self._objects.output.getDecorLine(f"{self._title}", 1, True)+"\n"
        else:
            prefix += self._objects.output.getDecorLine(f"Saved items", 1, True)+"\n"
        prefix += self._objects.output.getDecorLine() + "\n"


        height = 5

        history = self._history.getHistory()
        if len(history) == 0:
            for index in range(height):
                if index == (height//2):
                    prefix += self._objects.output.getDecorLine(self._emptyMessage)
                else:
                    prefix += self._objects.output.getDecorLine(" ")
                prefix += "\n"
            prefix += self._objects.output.getDecorLine() + "\n"
            prefix += self._prefixSuffix
            return prefix


        bottomIndex = self._index  + (height // 2)
        bottomIndex = min(bottomIndex, len(history)-1)

        topIndex = max(bottomIndex - (height - 1), 0)

        for index in range(topIndex, topIndex + height):
            if index < len(history):
                active = ">>>" if index == self._index else "   "
                if "name" in history[index]:
                    title =  history[index]["name"]
                else:
                    n = 36
                    title = history[index]["content"]
                    title = title.replace("\r\n", "\n").replace("\n", "\\n")
                    title = title[:n] + "..." if len(title) > n + 3 else title
                prefix += self._objects.output.getDecorLine(f" {active} {index+1}) {title}", 1, False)
            else:
                prefix += self._objects.output.getDecorLine(" ")
            prefix += "\n"
        prefix += self._objects.output.getDecorLine() + "\n"
        prefix += self._prefixSuffix

        return prefix


class CMCEditor:

    def __init__(self, objects, history, customHistory):
        self._quit          = False

        self._objects       = objects
        self._history       = history
        self._customHistory = customHistory
        self._singleHistory = None
        self._historyIndex  = -1
        self._currentBuffer = ""
        self._historyMode   = ""

        self._historyEnable = False
        self._savingHistoryEnable = False

        self._simplePrefix  = objects.output.getDecorLine() + "\n" +\
                              objects.output.getDecorLine("Input <ESC - exit, Alt+Enter/Alt+Space/Ctrl+Space - Enter> ", 0, False, " ", objects.output.lineLength()-1) + ": "
        self._prefix        = objects.output.getDecorLine() + "\n" +\
                              objects.output.getDecorLine("Input <Alt+s/Ctrl+s                     - Save command", 0, False, " ", objects.output.lineLength()-3) + ">\n" + \
                              objects.output.getDecorLine("      <Ctrl+Up/Ctrl+Down                - Command storage", 0, False, " ", objects.output.lineLength()-3) + ">\n" + \
                              objects.output.getDecorLine("      <ESC - Exit, Alt+Enter/Alt+Space/Ctrl+Space - Enter", 0, False, " ", objects.output.lineLength()-3) + "> : "
        self._customPefix   = "Input <ESC - exit, Alt+Enter/Alt+Space/Ctrl+Space - input> : "

        self._editor = ceditor.CEditor()
        options = self._editor.options()
        options.onKey  = self._onKey
        self._editor.options(options)

    def graySection(self):
        return self._editor.graySection()

    def read(self, content = ""):
        self._allowEmptyResult = False
        self._historyEnable = True
        self._savingHistoryEnable = True
        self._singleHistory = None
        options = self._editor.options()
        options.prefix  = self._prefix
        self._editor.options(options)
        self._editor.content(content)
        return self._editor.read()

    def simpleRead(self, content = ""):
        self._allowEmptyResult = True
        self._historyEnable = False
        self._savingHistoryEnable = False
        self._singleHistory = None
        options = self._editor.options()
        options.prefix  = self._simplePrefix
        self._editor.options(options)
        self._editor.content(content)
        return self._editor.read()

    def simpleReadWithHistory(self, history, content):
        self._allowEmptyResult = True
        self._historyEnable = True
        self._savingHistoryEnable = False
        self._singleHistory       = history
        options = self._editor.options()
        options.prefix  = self._prefix
        self._editor.options(options)
        self._editor.content(content)
        result = self._editor.read()
        self._singleHistory = None
        return result


    def quit(self, quitFlag = None):
        if quitFlag is not None:
            self._quit = quitFlag
        return self._quit

    class OutputSession:
        def __init__(self, editor):
            self._editor = editor
        def __enter__(self):
            self.prefix   = self._editor.options().prefix
            self.content  = self._editor.content()
            self.position = self._editor.position()

            options = self._editor.options()
            options.prefix = ""
            self._editor.options(options)
            self._editor.content("")

        def __exit__(self, exc_type, exc_val, exc_tb):
            options = self._editor.options()
            options.prefix = self.prefix
            self._editor.options(options)
            self._editor.content(self.content)
            self._editor.position(self.position)

    def _openCustomStorage(self):
        subeditor = CMCHistoryEditor(self._objects, self._customHistory, self._editor.content(), self._editor.position(), " History  | >Storage<", "history")

        outputSession = CMCEditor.OutputSession(self._editor)
        with outputSession:
            subeditor.read()
            outputSession.content  = subeditor.content()
            outputSession.position = subeditor.position()

        if subeditor.nextMode() is not None:
            self._openHistory()
            return

        exitKey = subeditor.exitKey()
        if not exitKey.isEmpty():
            self._onKey(editor, exitKey)

    def _openHistory(self):
        subeditor = CMCHistoryEditor(self._objects, self._history, self._editor.content(), self._editor.position(), ">History< |  Storage ", "custom")

        outputSession = CMCEditor.OutputSession(self._editor)
        with outputSession:
            subeditor.read()
            outputSession.content  = subeditor.content()
            outputSession.position = subeditor.position()

        if subeditor.nextMode() is not None:
            self._openCustomStorage()
            return

        exitKey = subeditor.exitKey()
        if not exitKey.isEmpty():
            self._onKey(editor, exitKey)

    def _openSingleHistory(self):
        subeditor = CMCHistoryEditor(self._objects, self._singleHistory, self._editor.content(), self._editor.position(), "", "")

        outputSession = CMCEditor.OutputSession(self._editor)
        with outputSession:
            subeditor.read()
            outputSession.content  = subeditor.content()
            outputSession.position = subeditor.position()

        exitKey = subeditor.exitKey()
        if not exitKey.isEmpty():
            self._onKey(editor, exitKey)


    def _onKey(self, editor, key):
        if key.key == "\t":
            key.key = " "

        if (key.isKeys(["Alt", "Up"]) or key.isKeys(["Ctrl", "Up"])) and self._historyEnable:
            if self._singleHistory is None:
                self._openHistory()
            else:
                self._openSingleHistory()
            return False

        if key.isKeys(["Alt", "s"]) or key.isKeys(["Ctrl", "s"]):
            self._saveCustomHistory()
            return False

        if key.isKeys(["Alt", "Enter"]) or key.isKeys(["Alt", " "]) or key.isKeys(["Ctrl", " "]):
            if not self._allowEmptyResult and len(self._editor.content().strip()) == 0:
                return False
            self._saveDefaultHistory()
            editor.stop()
            return False

        if key.isKeys(["Esc"]):
            self.quit(True)
            editor.stop()
            return False

    def _saveCustomHistory(self):
        originContent  = self._editor.content()
        originLines    = self._editor.lines()
        originPrefix   = self._editor.options().prefix
        originPosition = self._editor.position()

        self._editor.position(ceditor.CEditor.Position(len(originLines), len(originLines[-1])))

        self._objects.output.print("")
        self._objects.output.print("")
        self._objects.output.writeDecorLine()
        self._objects.output.writeDecorLine("Saving command to personal buffer")
        self._objects.output.writeDecorLine("Enter a name for saving")

        editor = CMCEditor(self._objects, None, None)
        customHistoryItemName = editor.simpleRead()
        if editor.quit():
            self._objects.output.print("")
            self._objects.output.writeDecorLine("", 1, True, "-")
            self._objects.output.print("Command canceled")
            self._objects.output.print("")
            self._editor.redrawFromCurrentCursor()
            return

        storage = self._customHistory
        if self._singleHistory is not None:
            storage = self._singleHistory

        customHistoryItem = {"content": originContent, "name": customHistoryItemName}
        storage.saveHistory([ {"content": originContent, "name": customHistoryItemName} ], True)
        customHistoryList = storage.getHistory()
        customHistoryList.append(customHistoryItem)
        storage.setHistory(customHistoryList)

        self._objects.output.print("")
        self._objects.output.writeDecorLine("", 1, True, "-")
        self._objects.output.print("Command saved successfully")
        self._objects.output.print("")

        self._editor.redrawFromCurrentCursor()


    def _saveDefaultHistory(self):
        if not self._savingHistoryEnable:
            return

        historyList = self._history.getHistory();
        content     = self._editor.content();

        if len(historyList) and historyList[-1]["content"] == content:
            return

        self._history.saveHistory([{"content": content}], True)
        self._history.getHistory().append({"content": content})



