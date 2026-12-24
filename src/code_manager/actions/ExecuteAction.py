import sys

from .Action import Action
from ..debug import log

if sys.platform.startswith('win'):
    from ..base.winexecutor import runUtf8
else:
    from ..base.posixexecutor import runUtf8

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
        try:
            commands = item["content"].splitlines()
            for command in commands:
                command = command.strip()
                if len(command) == 0:
                    continue
                self._print(data, self._objects.output.format("Executing command:"))
                self._print(data, self._objects.output.format(f"> {command}"))
                result = self._runStreamed(data, command)
                if result.returncode != 0:
                    self._print(data, self._objects.output.format(f"ERROR: The application finished with an error (code: {result.returncode})"))
        except Exception as e:
            log(f"ERROR: {e}")
            raise e

    def _runStreamed(self, data, command):
        state = {"stdout": "", "stderr": ""}

        def make_callback(key):
            pending = []

            def callback(text):
                if not text:
                    return
                state[key] += text
                while "\n" in text:
                    line, text = text.split("\n", 1)
                    self._print(data, line.rstrip("\r"))
                if text:
                    pending.append(text)

            callback.pending = pending
            return callback

        on_output = make_callback("stdout")
        on_error = make_callback("stderr")

        result = runUtf8(command, onOutput=on_output, onError=on_error)

        for callback in (on_output, on_error):
            tail = "".join(callback.pending)
            callback.pending = []
            if tail:
                self._print(data, tail.rstrip("\r"))

        if not state["stdout"] and result.stdout:
            self._print(data, result.stdout)
        if not state["stderr"] and result.stderr:
            if state["stdout"]:
                self._print(data, "")
            self._print(data, result.stderr)
        return result


    def _print(self, data, msg):
        msg = str(msg) if msg is not None else ""
        log(msg)
        self._objects.output.print(msg)
        data["content"] += msg+"\n"
