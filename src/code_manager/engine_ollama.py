import re
import subprocess
import requests
import datetime
import time
import json

from .debug import log

class EngineOllama:
    def __init__(self, objects):
        self._objects = objects

    def start(self, data = None):
        self._selectModel(data)
        self._selectUrl(data)

    def stop(self):
        pass

    def request(self):
        payload = {
            "model": self._objects.options.model,
            "messages": self._objects.handler.history,
            "stream": True,
            "think": self._objects.options.client["think"],
            "options": {
            }
        }

        headers = {}
        if self._objects.options.client["ollama_key"] != None:
            headers["Authorization"] = "Bearer " + self._objects.options.client["ollama_key"]

        if self._objects.options.client["temperature"] != None:
            payload["options"]["temperature"] = self._objects.options.client["temperature"]
        if self._objects.options.client["num_ctx"] != None:
            payload["options"]["num_ctx"] = self._objects.options.client["num_ctx"]
        if self._objects.options.client["num_predict"] != None:
            payload["options"]["num_predict"] = self._objects.options.client["num_predict"]
        if self._objects.options.client["num_gpu"] != None:
            payload["options"]["num_gpu"] = self._objects.options.client["num_gpu"]
        if self._objects.options.client["num_thread"] != None:
            payload["options"]["num_thread"] = self._objects.options.client["num_thread"]
        if self._objects.options.client["think"] != None:
            payload["options"]["think"] = self._objects.options.client["think"]
        if self._objects.options.client["draft_num_predict"] != None:
            payload["options"]["draft_num_predict"] = self._objects.options.client["draft_num_predict"]
        if self._objects.options.client["mmap"] != None:
            payload["options"]["use_mmap"] = self._objects.options.client["mmap"]
        if self._objects.options.client["flash_attention"] != None:
            payload["options"]["flash_attention"] = self._objects.options.client["flash_attention"]

        print(f"Current time: {str(datetime.datetime.now())}");
        print(payload["options"]);

        return requests.post(self._objects.options.client["ollama_host"] + "/api/chat", json=payload, stream=True, headers=headers, timeout=(10*60*60, 10*60*60))

    def chunk(self, chunk):
        data = json.loads(chunk.decode('utf-8'))
        return data


    def _listModels(self, data = None):
        models = self._getListModel(data)

        modelIndex = -1
        for i, model in enumerate(models):
            if model["name"] == self._objects.options.model:
                modelIndex = i
                break;

        if len(models) == 0:
            raise Exception("Failed to determine the available models")
            return

        self._printModels(models, modelIndex)

    def _getListModel(self, data = None):
        output = ""
        command = ["ollama", "list"]
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            output += procResult.stdout
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Failed to execute the command (${{1}}$): ${{2}}$", scommand, e) )

        lines = output.splitlines()

        if len(lines) == 0:
            raise Exception("Failed to get the list of available models. Start ollama and pull the models")

        header = lines.pop(0)

        headerItems = re.findall(r"([\S]+[\s]+)", header)
        models = []
        for line in lines:
            line = line.strip()
            if len(line):
                pos         = 0
                end         = len(headerItems[0])
                modelName   = line[pos:end].strip()
                pos         = end

                end     += len(headerItems[1])
                modelId = line[pos:end].strip()
                pos     = end

                end     += len(headerItems[2])
                modelSize = line[pos:end].strip()
                pos     = end

                end     += len(headerItems[3])
                modelModified = line[pos:end].strip()
                pos     = end

                models.append({
                    "full-name": modelName,
                    "name":      modelName.split(":")[0],
                    "suffix":    modelName.split(":")[1] if len(modelName.split(":")) > 1 else "",
                    "id":        modelId,
                    "size":      modelSize,
                    "modified":  modelModified
                    })
        return models

    def _printModels(self, models, modelIndex = -1):
        columns = [2, 0, 0, 0, 0, 0]
        reserve = 3
        counter = 1

        for index, model in enumerate(models):
            c = 1
            columns[c] = max(len(str(counter)) + reserve, columns[c])
            c += 1
            columns[c] = max(len(model["name"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(model["suffix"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(model["size"]) + reserve, columns[c])
            c += 1
            columns[c] = max(len(model["modified"]) + reserve, columns[c])
            counter += 1
        counter = 1
        self._objects.output.print("List of available models:")
        for index, model in enumerate(models):
            selection = ""
            if index == modelIndex:
                selection = "*"

            self._objects.output.print(
                    selection.ljust(columns[0]) +
                    str(counter).ljust(columns[1]) +
                    model["name"].ljust(columns[2]) +
                    model["suffix"].ljust(columns[3]) +
                    model["size"].ljust(columns[4]) +
                    model["modified"].ljust(columns[5])
                    )
            counter += 1
        self._objects.output.print("")

    def _inputDialogSelectModel(self, models, modelIndex = -1):
        self._printModels(models, modelIndex)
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

    def _selectModel(self, data = None):
        models = self._getListModel(data)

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

        self._inputDialogSelectModel(models, modelIndex)


    def _selectUrl(self, data = None):
        self._objects.output.writeDecorLine()
        self._objects.output.writeDecorLine("Enter the connection url")
        self._objects.output.writeDecorLine("The API key is specified after #")
        self._objects.output.writeDecorLine("Example: http://localhost:11434#MY_API_KEY")

        host = self._objects.options.client["ollama_host"]
        userInput = self._objects.editor.simpleRead(host)
        items = userInput.split("#")

        self._objects.options.client["ollama_host"] = items[0]
        if len(items) > 1:
            self._objects.options.client["ollama_key"] = items[1]

        self._objects.output.print("")



