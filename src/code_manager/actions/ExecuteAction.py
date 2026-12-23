import subprocess
from .Action import Action
import traceback

class ExecuteAction(Action):
    def __init__(self, objects):
        self._objects = objects
    def name(self):
        return "execute"
    def quit(self):
        return False
    def noresponce(self):
        return True
    def printHelp(self):
        self._objects.output.print("  [[execute - Executes the scheduled actions")
        self._objects.output.print("               Example: [[save $1/]]")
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
                            self._execute(item)
                            return;
                raise Exception(f"\nCommand with index {index+1} not found")
            else:
                for scriptItem in self._objects.handler.assistantScriptBuffer:
                    if scriptItem["type"] == "block":
                        if scriptItem["tag"] == "shell":
                            self._execute(scriptItem)
        except Exception as e:
            raise Exception(f"\nFailed to execute the command: {e}")

    def _execute(self, item):
        commands = item["content"].splitlines()
        for command in commands:
            command = command.strip()
            if len(command) == 0:
                continue
            self._objects.output.print("Executing command:")
            self._objects.output.print(f"> {command}")
            result = subprocess.run(command, shell=True, capture_output=True, text=True, encoding="utf-8")
            output = ""
            output += result.stdout
            if len(output) != 0 and len(result.stderr):
                output += "\n"
            output += result.stderr
            if result.returncode != 0:
                self._objects.output.print(f"ERROR: The application finished with an error (code: {result.returncode})")
