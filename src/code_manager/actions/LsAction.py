import os
from .Action import Action
from .. import file_operations

class LsAction(Action):
    def __init__(self, objects):
        self._objects = objects
    def name(self):
        return "ls"
    def quit(self):
        return False
    def noresponce(self):
        return True
    def printHelp(self):
        self._objects.output.print("  [[ls       - List the contents of a directory")
        self._objects.output.print("               Example: [[ls include/mylibrary /]]")
        self._objects.output.print("               <DIRECORTY> Specifies a directory; if not specified, the current directory is used.")
        self._objects.output.print("               <--nosend>      Prints the result to the terminal, but does not send it to the model")
        self._objects.output.print("               /]]")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        path = data["param"].strip()
        if not path:
            path = "."
        path = file_operations.resolvePath(self._objects.handler.options, path)
        try:
            self._objects.output.print("")
            self._objects.output.print("Path ${{1}}$", path)
            self._objects.output.print("----------------------------------------------------------")

            items = sorted(os.listdir(path))
            directories = []
            files = []

            for item in items:
                full_path = os.path.join(path, item)
                if os.path.isdir(full_path):
                    directories.append(item)
                else:
                    files.append(item)

            self._objects.output.print("")
            self._objects.output.print("Directories:")
            for dir_name in directories:
                self._objects.output.print("  ${{1}}$", dir_name)

            self._objects.output.print("")
            self._objects.output.print("Files:")
            for file_name in files:
                self._objects.output.print("  ${{1}}$", file_name)
        except FileNotFoundError:
            raise Exception( self._objects.output.format("Error: The directory '${{1}}$' does not exist", path) )
        except PermissionError:
            raise Exception( self._objects.output.format("Error: Permission denied for directory '${{1}}$'", path) )

