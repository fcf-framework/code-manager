from .Action import Action

class HelpAction(Action):
    def __init__(self, objects):
        self._objects = objects
    def name(self):
        return "help"
    def quit(self):
        return False
    def noresponce(self):
        return True
    def printHelp(self):
        self._objects.output.print("Management commands:")
        self._objects.output.print("  [[file     - Attaches the contents of a file to a request")
        self._objects.output.print("               Example: [[file main.cpp/]]")
        self._objects.output.print("               <PATH>     Path to a file")
        self._objects.output.print("               <--nosend> Prints the result to the terminal, but does not send it to the model")
        self._objects.output.print("             /]]")

        for action in self._objects.handler.getActions():
            if action.name() != "help":
                action.printHelp()
        self._objects.output.print("  [[help/]]  - Prints help. (No server request)")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        self.printHelp()

