import os
import sys
import json
from pathlib import Path
from .       import jsonex
from .       import file_operations

class InputHistory():
    def __init__(self, objects, history_file="history"):
        self._objects        = objects
        self._history        = []
        self._historyFile    = self._getCacheFile(history_file)
        self._historyDir     = self._getCacheDir()

    def initialize(self):
        self._loadHistory()

    def getHistoryFile(self):
        return self._historyFile

    def getHistory(self):
        return self._history

    def setHistory(self, history):
        self._history = history

    def saveHistory(self, history: list, appendMode = True):
        self._prepareHistoryFile()
        writeMode = "a"
        storedHistory = []
        if appendMode:
            try:
                storedHistory = self._loadHistory(True)
            except Exception as e:
                writeMode = "w"
        else:
            writeMode = "w"

        content = ""

        if len(storedHistory) + len(history) > self._objects.options.maxTerminalHistorySize:
            storedHistorySize = min(len(storedHistory), max(self._objects.options.maxTerminalHistorySize - len(history), 0))
            historySize = min(len(history), max(self._objects.options.maxTerminalHistorySize - storedHistorySize, 0))
            if storedHistorySize != len(storedHistory):
                writeMode = "w"
                storedHistory = storedHistory[-storedHistorySize:]
                content += json.dumps(storedHistory, indent=0)
                content = content.strip(" \t\n,[]")
                content += ",\n"
            if historySize != len(history):
                history = history[-historySize:]

        newLinesContent = json.dumps(history, indent=0)
        content += newLinesContent.strip(" \t\n,[]")
        content += ",\n"
        try:
            with open(self._historyFile, writeMode) as file:
                file.write(content)
        except Exception as e:
            raise Exception( self._objects.output.format("Error writing to the history file ${{1}}$: ${{2}}$", str(self._historyFile), e) )

    def _prepareHistoryFile(self):
        self._historyDir.mkdir(parents=True, exist_ok=True)
        self._historyFile.touch(exist_ok=True)

    def _loadHistory(self, checkOnly = False):
        self._prepareHistoryFile()
        content = "["
        content += file_operations.readFile(self._objects.output, None, self._historyFile).strip().strip(",[]\t \n")
        content += "]"
        history = []
        try:
            history = jsonex.JsonParser(self._objects.output).parse(content, False)
        except Exception as e:
            raise Exception( self._objects.output.format("Invalid history file format ${{1}}$: ${{2}}$", str(self._historyFile), e) )
        if not checkOnly:
            self._history = history
        return history

    def _getCacheFile(self, history_file):
        return self._getCacheDir() / history_file

    def _getCacheDir(self):
        home = Path.home()
        if sys.platform == "win32":
            return Path(os.getenv("APPDATA", home / "AppData/Roaming")) / self._objects.options.appName
        elif sys.platform == "darwin":
            return home / "Library/Application Support" / self._objects.options.appName
        else:
            return home / ".cache" / self._objects.options.appName

