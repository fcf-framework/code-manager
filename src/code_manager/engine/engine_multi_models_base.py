import requests

class EngineMultiModelsBase:
    def __init__(self, objects, hostParamName, keyParamName):
        self._objects = objects
        self._hostParamName = hostParamName
        self._keyParamName = keyParamName

    def query(self, url, jsonData, stream, postMode):
        headers = {}
        if self._objects.options.client[self._keyParamName] != None:
            headers["Authorization"] = "Bearer " + self._objects.options.client[self._keyParamName].strip()
        if postMode:
            return requests.post(url, json=jsonData, stream=stream, headers=headers, timeout=(10*60*60, 10*60*60))
        else:
            return requests.get(url, stream=stream, headers=headers, timeout=(10*60*60, 10*60*60))


    def modelList(self, data = None):
        models = []
        """
        for model in responceModels:
            models.append({
                "full-name": model["name"],
                "name":      model["name"].split(":")[0],
                "suffix":    model["name"].split(":")[1] if len(model["name"].split(":")) > 1 else "",
                "id":        model["digest"],
                "size":      model["size"],
                "modified":  model["modified_at"]
                })
        """
        return models


    def showModelSelectDialog(self, data = None):
        models = self.modelList(data)

        modelIndex = -1
        for i, model in enumerate(models):
            if model["name"] == self._objects.options.model:
                modelIndex = i
                break;

        if data is not None and "--init" in data["params"]:
            found = False
            if self._objects.options.model != "":
                for i, model in enumerate(models):
                    if model["name"] == self._objects.options.model:
                        found = True
                        break;
                if found == False:
                    self._objects.output.print("The model specified in the configuration '${{1}}$' was not found", self._objects.options.model)
                    self._objects.output.print("")
                else:
                    return
            else:
                self._objects.output.print("No default model is set.")
                self._objects.output.print("To avoid performing these actions every time you can set this parameter in the configuration file.")
                self._objects.output.print("")

        if len(models) == 0:
            raise Exception("Failed to determine the available models")
            return

        self._objects.output.print("")

        self.showModelSelectDialogByIndex(models, modelIndex)

        self._objects.output.print("")

    def showUrlSelectDialog(self, data = None):
        self._objects.output.writeDecorLine()
        self._objects.output.writeDecorLine("Enter the connection url")
        self._objects.output.writeDecorLine("The API key is specified after #")
        self._objects.output.writeDecorLine("Example: http://localhost:11434#MY_API_KEY")

        host = self._objects.options.client[self._hostParamName]
        userInput = self._objects.editor.simpleRead(host)
        items = userInput.split("#")

        self._objects.options.client[self._hostParamName] = items[0]
        if len(items) > 1:
            self._objects.options.client[self._keyParamName] = items[1]

        self._objects.output.print("")


    def showModelSelectDialogByIndex(self, models, modelIndex = -1):
        self.printModels(models, modelIndex)
        while True:
            self._objects.output.writeDecorLine()
            self._objects.output.writeDecorLine("Enter the model number")
            userInput = self._objects.editor.simpleRead()
            if self._objects.editor.quit():
                self._quit = True
                return
            try:
                index = int(userInput) - 1
                if index < 0:
                    raise Exception("")
                self._objects.options.model = models[index]["name"]

                self._objects.output.print("")
                self._objects.output.print("Selected model: " + self._objects.options.model)
            except Exception:
                self._objects.output.error("")
                self._objects.output.firstLineError("The model number entered is incorrect")
                self._objects.output.error("")
                continue
            break

    def printModels(self, models, modelIndex = -1):
        columns = [2, 0, 0, 0, 0, 0]
        reserve = 3

        def modelStrings(counter, model):
            size = self._objects.output.friendlySize(model["size"]) if str(model["size"]) != "" else ""
            modified = self._objects.output.friendlyDate(model["modified"]) if str(model["modified"]) else ""
            return {
                    "counter":  str(counter),
                    "name":     str(model["name"]),
                    "suffix":   str(model["suffix"]),
                    "size":     size,
                    "modified": modified
            }

        for index, model in enumerate(models):
            modelStr = modelStrings(index+1, model)
            c = 1
            columns[c] = max(len(modelStr["counter"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(modelStr["name"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(modelStr["suffix"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(modelStr["size"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(modelStr["modified"]) + reserve, columns[c])

        self._objects.output.print("List of available models:")
        for index, model in enumerate(models):
            selection = ""
            if index == modelIndex:
                selection = "*"
            modelStr = modelStrings(index+1, model)
            self._objects.output.print(
                    selection.ljust(columns[0]) +
                    modelStr["counter"].ljust(columns[1]) +
                    modelStr["name"].ljust(columns[2]) +
                    modelStr["suffix"].ljust(columns[3]) +
                    modelStr["size"].ljust(columns[4]) +
                    modelStr["modified"].ljust(columns[5])
                    )

        self._objects.output.print("")


