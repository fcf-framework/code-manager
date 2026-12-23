import re
from pathlib import Path
from .Action import Action
from .. import file_operations

class FilesAction(Action):
    def __init__(self, objects):
        self._objects = objects
        self._noresponce = True
    def name(self):
        return "files"
    def quit(self):
        return False
    def noresponce(self):
        return self._noresponce
    def printHelp(self):
        self._objects.output.print("  [[files    - Recursively prints the list of files with their content")
        self._objects.output.print("               Example: [[files include --list --name=\".*\\.cpp\" --name=\".*\\.hpp\" /]]")
        self._objects.output.print("               <directory>          Path to the directory, the current directory is used if it is not set")
        self._objects.output.print("               <--list>             Prints only file paths, without their content")
        self._objects.output.print("               <--name=\"PATTERN\">   Searches only by the given regular expression pattern.")
        self._objects.output.print("                                    The parameter can be declared several times")
        self._objects.output.print("               <--ignore=\"PATTERN\"> Ignores files matching the given regular expression")
        self._objects.output.print("                                    The parameter can be declared several times")
        self._objects.output.print("               <--nosend>           Prints the result to the terminal, but does not send it to the model")
        self._objects.output.print("               /]]")

    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        self._objects.output.print("")

        if "--show" in data["params"]:
            self._noresponce = True
        else:
            self._noresponce = False
            data["content"] = ""
            data["notag"] = True

        names=[".*"]
        if "--name" in data["args"]:
            names = data["args"]["--name"]
        for i,item in enumerate(names):
            names[i] = self._regCompile(names[i])

        currentIgnores=[]
        if "--ignore" in data["args"]:
            currentIgnores = data["args"]["--ignore"]
        allIgnores = [
                ["^(?:.*/)?__pycache__/.*"],
                [],
                currentIgnores,
                ]
        for ignores in allIgnores:
            for i,item in enumerate(ignores):
                ignores[i] = self._regCompile(ignores[i])

        skipDir = True
        directory = self._objects.handler.options.directory
        if len(data["param"]) and data["param"][0] != "-":
            directory=data["param"]
            skipDir = False

        self._printDir(data, directory, names, allIgnores, skipDir)
    def _printDir(self, data, directory, matchs, allIgnores, skipDir = False):
        files=Path(directory).rglob("*")
        for file in files:
            if not file.is_file():
                continue
            disable=True

            friendlyFilePath = str(file)
            if skipDir:
                pos = friendlyFilePath.find(str(directory))
                if pos == 0:
                    friendlyFilePath = friendlyFilePath[len(str(directory)):]
                    friendlyFilePath = friendlyFilePath.strip("/\\")

            for nameReg in matchs:
                if nameReg.match(friendlyFilePath):
                    disable = False
                    break
            if disable:
                continue
            for part in file.parts:
                if part.startswith('.'):
                    disable=True
            if disable:
                continue
            for ignores in allIgnores:
                for ignore in ignores:
                    if ignore.match(friendlyFilePath):
                        disable = True
                        break
                if disable:
                    break
            if disable:
                continue
            if not file.is_dir():
                skipDirPath = str(directory) if skipDir else ""
                self._printFile(data, file, skipDirPath)
    def _regCompile(self, source):
        try:
            return re.compile(source)
        except Exception as e:
            raise Exception( self._objects.output.format("Regular expression '${{1}}$' is invalid: ${{2}}$", source, e) )
    def _printFile(self, data, file, skipDirPathStr = ""):
        friendlyFilePath = str(file)
        if len(skipDirPathStr):
            pos = friendlyFilePath.find(skipDirPathStr)
            if pos == 0:
                friendlyFilePath = friendlyFilePath[len(skipDirPathStr):]
                friendlyFilePath = friendlyFilePath.strip("/\\")
        content=""
        if "--list" in data["params"]:
            content += "  "
            content += str(friendlyFilePath)
        else:
            content += "[[file " + str(friendlyFilePath) + "/]]\n"
            content += file_operations.readFile(self._objects.output, self._objects.handler.options, file)
            content += "\n[[/file]]"
        if "--show" in data["params"]:
            self._objects.output.print(content)
        else:
            data["content"] += content
            data["content"] += "\n"

