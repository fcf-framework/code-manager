import re
import subprocess
from .Action import Action

class DiffAction(Action):
    def __init__(self, objects):
        self._objects = objects
    def name(self):
        return "diff"
    def quit(self):
        return False
    def noresponce(self):
        return False
    def printHelp(self):
        self._objects.output.print(" [[diff/]] - Output the result as diff")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        data["notag"] = True
        data["content"] = self._objects.options.prompts["diff_cmd"]

