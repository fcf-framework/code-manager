import subprocess
from .Action import Action
import traceback
from ..debug import log

class ExecuteAction(Action):
    def __init__(self, objects):
        self._objects = objects
    def name(self):
        return "execute"
    def quit(self):
        return False
    def noresponce(self):
        return False
    def printHelp(self):
        self._objects.output.print("  [[execute - Executes the scheduled actions")
        self._objects.output.print("               Example: [[execute --nosend/]]")
        self._objects.output.print("               Example: [[execute $1/]]")
        self._objects.output.print("               <$NUMBER>        Executes the command with sequence number NUMBER from the model responses")
        self._objects.output.print("                                The last printed command is the first one. Counting from 1")
        self._objects.output.print("               <--nosend>       Prints the result to the terminal, but does not send it to the model")
        self._objects.output.print("               /]]")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def sendAction(self, data):
        self._objects.output.print("")
        data["notag"] = True
        try:
            param = data["param"].strip()
            if len(param) != 0 and param[0] == "$":
                index = 0
                try:
                    index = int(param[1:]) - 1
                except Exception as e:
                    raise Exception(f"Invalid index in the [[save]] block: {e}")
                currentIndex = -1
                for item in reversed(self._objects.handler.scriptHistory):
                    if item["type"] == "block" and (item["tag"] == "shell") :
                        currentIndex += 1
                        if currentIndex == index:
                            self._execute(data, item)
                            return;
                raise Exception(f"\nCommand with index {index+1} not found")
            else:
                for scriptItem in self._objects.handler.assistantScriptBuffer:
                    if scriptItem["type"] == "block":
                        if scriptItem["tag"] == "shell":
                            self._execute(data, scriptItem)

        except Exception as e:
            raise Exception(f"\nFailed to execute the command: {e}")

    def _execute(self, data, item):
        commands = item["content"].splitlines()
        for command in commands:
            command = command.strip()
            if len(command) == 0:
                continue
            self._print(data, self._objects.output.format("Executing command:"))
            self._print(data, self._objects.output.format(f"> {command}"))
            result = subprocess.run(command, shell=True, capture_output=True, text=True, encoding="utf-8")
            self._print(data, result.stdout)
            if len(result.stdout) != 0 and len(result.stderr):
                self._print(data, "")
            self._print(data, result.stderr)
            if result.returncode != 0:
                self._print(data, self._objects.output.format(f"ERROR: The application finished with an error (code: {result.returncode})"))

    def _print(self, data, msg):
        self._objects.output.print(msg)
        data["content"] += msg+"\n"
