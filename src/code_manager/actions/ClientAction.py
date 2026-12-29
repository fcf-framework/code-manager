import re
import subprocess
import traceback

from .Action import Action
from ..debug import log

class ClientAction(Action):
    def __init__(self, objects):
        self._objects = objects
        self._quit    = False
    def name(self):
        return "client"
    def quit(self):
        return self._quit
    def noresponce(self):
        return True
    def printHelp(self):
        self._objects.output.print("  [[client   - Client settings. (No server request)")
        self._objects.output.print("               Example: [[client --select-model/]]")
        self._objects.output.print("               <--select-engine> Opens the engine/model selection dialog")
        self._objects.output.print("               <--list-model>    Prints the list of available models")
        self._objects.output.print("               <--list-options>  Prints the list of application options and their values")
        self._objects.output.print("               <--set-option-PARAM_NAME>=VALUE    Sets the configuration parameter value")
        self._objects.output.print("               /]]")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        self._quit = False
        if "--select-engine" in data["params"]:
            self._selectEngine(data)
        elif "--list-model" in data["params"]:
            self._listModels(data)
        elif "--list-options" in data["params"]:
            self._listOptions(data)
        for key, value in data["args"].items():
            prefix = "--set-option-"
            found = key.find(prefix)
            if found == -1:
                continue
            paramKey = key[len(prefix):]
            self._objects.options.set(paramKey, value[-1])

    def _listOptions(self, data):
        self._objects.output.print("")
        self._objects.output.print("Application settings:")
        options = self._objects.options.options()
        for name, info in options.items():
            if name.endswith("*"):
                nameArr = name.split(".")
                nameArr.pop()
                parentName = ".".join(nameArr)
                obj = self._objects.options.get(parentName)
                for k, value in obj.items():
                    itemPath = parentName + "." + k
                    if itemPath not in options:
                        self._objects.output.print("  ${{1}}$ - ${{2}}$", itemPath, info["help"])
                        self._objects.output.print("    value:   ${{1}}$", value)
            else:
                value = str(self._objects.options.get(name))
                maxValueLen = 128
                if len(value) > maxValueLen:
                    value = value[0:maxValueLen] + "..."
                default = str(info["default"])
                if len(default) > maxValueLen:
                    default = default[0:maxValueLen] + "..."
                self._objects.output.print("  ${{1}}$ - ${{2}}$", name, info["help"])
                self._objects.output.print("    default: ${{1}}$", default)
                self._objects.output.print("    value:   ${{1}}$", value)

    def _selectEngine(self, data):
        engines = self._objects.engines.engines()

        engineIndex = -1
        for i, engine in enumerate(engines):
            if engine[0] == self._objects.options.client["engine"]:
                engineIndex = i
                break;

        self._inputDialogSelectEngine(engines, engineIndex)

        if self._quit:
            if "--init" in data["params"]:
                self._objects.output.print("")
            return

        self._objects.engines.setCurrent(self._objects.options.client["engine"]);

    def _printEngines(self, engines, engineIndex):
        self._objects.output.print("List of available clients:")
        for i, engine in enumerate(engines):
            select = ""
            if i == engineIndex:
                select = "*"
            line = select.ljust(2) + str(i+1).ljust(3) + " " + engine[1]
            self._objects.output.print(line)
        self._objects.output.print("")


    def _inputDialogSelectEngine(self, engines, engineIndex = -1):
        self._printEngines(engines, engineIndex)
        while True:
            self._objects.output.writeDecorLine()
            self._objects.output.writeDecorLine("Enter the client number")
            userInput = self._objects.editor.simpleRead()
            if self._objects.editor.quit():
                self._quit = True
                return
            try:
                index = int(userInput) - 1
                if index < 0:
                    raise Exception("")
                self._objects.options.client["engine"] = engines[index][0]

                self._objects.output.print("")
                self._objects.output.print("Selected client: " + self._objects.options.client["engine"])
                self._objects.output.print("")
            except Exception as e:
                self._objects.output.error("")
                self._objects.output.firstLineError("The model number entered is incorrect")
                self._objects.output.error("")
                continue
            break

    def _inputDialogHost(self, engines, engineIndex = -1):
        pass



