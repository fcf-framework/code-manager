import re
import requests
import datetime
import time
import json

from .engine_multi_models_base import EngineMultiModelsBase
from .. import input_history
from ..query import joinUrl
from ..debug import log

class EngineOllama(EngineMultiModelsBase):
    def __init__(self, objects):
        customHistory = input_history.InputHistory(objects, "ollama_connection_storage")
        try:
            customHistory.initialize()
        except Exception as e:
            objects.output.firstLineError("Error initializing command history: ${{1}}$", e)
            objects.output.error("")
            if objects.options.trace_error:
                traceback.print_exc()

        super().__init__(objects, customHistory, "ollama_host", "ollama_key", "ollama_models_query_suffix", "ollama_chat_query_suffix")


    def start(self, data = None):
        self.showUrlSelectDialog(data)
        self.showModelSelectDialog(data)

    def stop(self):
        pass

    def request(self):
        payload = {
            "model": self._objects.options.model,
            "messages": self._objects.handler.history,
            "stream": True,
            "think": self._objects.options.client["thinking"],
            "options": {
            }
        }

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
        if self._objects.options.client["thinking"] != None:
            payload["options"]["think"] = self._objects.options.client["thinking"]
        if self._objects.options.client["draft_num_predict"] != None:
            payload["options"]["draft_num_predict"] = self._objects.options.client["draft_num_predict"]
        if self._objects.options.client["mmap"] != None:
            payload["options"]["use_mmap"] = self._objects.options.client["mmap"]
        if self._objects.options.client["flash_attention"] != None:
            payload["options"]["flash_attention"] = self._objects.options.client["flash_attention"]

        printPayload = payload.copy()
        del printPayload["messages"]

        self._objects.output.print("Current time           : ${{1}}$", self._objects.output.friendlyDate(datetime.datetime.now()))
        self._objects.output.print("Request fields         : ${{1}}$", printPayload)
        self._objects.output.print("Thinking...")
        self._objects.output.print("")

        suffix  = self._objects.options.client["ollama_chat_query_suffix"]
        url     = joinUrl(self._objects.options.client["ollama_host"], suffix)

        return self.query(url, payload, True, True)

    def chunk(self, chunk):
        data = json.loads(chunk.decode('utf-8'))
        return data

    def modelList(self, data = None):
        output  = ""
        suffix  = self._objects.options.client["ollama_models_query_suffix"]
        url     = joinUrl(self._objects.options.client["ollama_host"], suffix)
        try:
            responce = self.query(url, {}, False, False)
            if responce.status_code != 200:
                raise Exception(self._objects.output.format("Wrong responce code ${{1}}$", responce.status_code))
            responceModels = responce.json().get("models")
        except Exception as e:
            raise Exception( self._objects.output.format("Failed to toget info from url (${{1}}$): ${{2}}$", url, e) )

        if not isinstance(responceModels, list) or len(responceModels) == 0:
            raise Exception("Failed to get the list of available models. Start ollama and pull the models")

        models = []
        for model in responceModels:
            models.append({
                "full-name": model["name"],
                "name":      model["name"].split(":")[0],
                "suffix":    model["name"].split(":")[1] if len(model["name"].split(":")) > 1 else "",
                "id":        model["digest"],
                "size":      model["size"],
                "modified":  model["modified_at"]
                })
        return models


