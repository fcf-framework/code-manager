from .Action import Action

class ClearAction(Action):
    def __init__(self, objects):
        self._objects  = objects
    def name(self):
        return "clear"
    def noresponce(self):
        return True
    def quit(self):
        return False
    def printHelp(self):
        self._objects.output.print("  [[clear/]] - Clear history. (No server request)")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        self._objects.handler.clearHistory()

