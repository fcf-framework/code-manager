from .Action import Action

class EchoAction(Action):
    def __init__(self, objects):
        self._objects = objects
        self._noresponce = False
    def name(self):
        return "echo"
    def noresponce(self):
        return self._noresponce
    def quit(self):
        return False
    def printHelp(self):
        self._objects.output.print("  [[echo     - Print the request sent to the terminal before sending it,")
        self._objects.output.print("               in the form the model receives it")
        self._objects.output.print("               Example: [[echo --nosend/]]")
        self._objects.output.print("               <--full> - Prints all data including history")
        self._objects.output.print("               <--history> - Prints history")
        self._objects.output.print("               <--nosend> - Blocks sending the request to the model")
        self._objects.output.print("               /]]")
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        self._objects.output.print("______________________________")
        self._objects.output.print("Data sent to the server:")
        if "--full" in data["params"] or "--history" in data["params"]:
            printContent=""
            for element in history:
                printContent+= f"ROLE {element['role']}:\n_ _ _ _ _ _ _ _ _ _ _ _ _ _ _\n{element['content']}\n"
            if "--full" in data["params"]:
                printContent+= f"ROLE user:\n_ _ _ _ _ _ _ _ _ _ _ _ _ _ _\n{content}\n"
            self._objects.output.print(printContent)
        else:
            self._objects.output.print(content)
    def sendAction(self, data):
        self._noresponce = False
        if "--nosend" in data["params"]:
            self._noresponce = True
        data["notag"] = True

