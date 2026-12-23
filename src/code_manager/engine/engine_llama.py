import datetime
import time
import json

from .engine_multi_models_base import EngineMultiModelsBase
from .. import input_history
from ..query import joinUrl
from ..debug import log

class EngineLlama(EngineMultiModelsBase):
    def __init__(self, objects):
        customHistory = input_history.InputHistory(objects, "llama_connection_storage")
        try:
            customHistory.initialize()
        except Exception as e:
            objects.output.firstLineError("Error initializing command history: ${{1}}$", e)
            objects.output.error("")
            if objects.options.traceError:
                traceback.print_exc()

        super().__init__(objects, customHistory, "llama_host", "llama_key", "llama_models_query_suffix", "llama_chat_query_suffix")


    def start(self, data = None):
        self.showUrlSelectDialog(data)
        self.showModelSelectDialog(data)
    def stop(self):
        pass
    def request(self):
        suffix  = self._objects.options.client["llama_chat_query_suffix"]
        url     = joinUrl(self._objects.options.client["llama_host"], suffix)
        version = 4 if "v4" in url.split("?")[0].split("/") else 1

        payload = {
            "messages": self._objects.handler.history,
            "stream": True,
            "chat_template_kwargs": {}
        }
 
        if self._objects.options.client["temperature"] != None:
            payload["temperature"] = self._objects.options.client["temperature"]
        if self._objects.options.client["num_predict"] != None and self._objects.options.client["num_predict"] > 0:
            payload["max_tokens"] = self._objects.options.client["num_predict"]
        if self._objects.options.client["thinking"] != None:
            if version < 4:
                payload["chat_template_kwargs"]["enable_thinking"] = self._objects.options.client["thinking"]
            else:
                payload["thinking"] = {}
                payload["thinking"]["type"] = "enabled" if self._objects.options.client["thinking"] else "disabled"
        if self._objects.options.model != None and len(self._objects.options.model):
            payload["model"] = self._objects.options.model

        printPayload = payload.copy()
        del printPayload["messages"]

        self._objects.output.print("Current time           : ${{1}}$",  self._objects.output.friendlyDate(datetime.datetime.now()))
        self._objects.output.print("Request fields         : ${{1}}$", printPayload)
        self._objects.output.print("Thinking...")
        self._objects.output.print("")


        return self.query(url, payload, True, True)

    def chunk(self, chunk):
        if not chunk:
            return None

        line = chunk.decode("utf-8").strip()
        if not line or line.startswith(":"):
            return None

        if line.startswith("data: "):
            line = line[6:].strip()

        if line == "[DONE]":
            return {
                "done": True,
                "prompt_eval_count": 0,
                "message": {
                    "content": "",
                    "thinking": "",
                },
            }
        data = json.loads(line)

        usage = data.get("usage") or {}
        prompt_tokens = usage.get("prompt_tokens", 0)

        content = ""
        thinking = ""
        done = False

        choices = data.get("choices") or []
        if choices:
            choice = choices[0]
            delta = choice.get("delta") or {}

            content = delta.get("content") or ""

            thinking = delta.get("reasoning_content") or delta.get("reasoning") or ""

            if choice.get("finish_reason") is not None:
                done = True

        return {
            "done": done,
            "prompt_eval_count": prompt_tokens,
            "message": {
                "content": content,
                "thinking": thinking,
            },
        }

    def modelList(self, data = None):
        suffix  = self._objects.options.client["llama_models_query_suffix"]
        url     = joinUrl(self._objects.options.client["llama_host"], suffix)
        version = 4 if "v4" in url.split("?")[0].split("/") else 1

        try:
            responce = self.query(url, {}, False, False)
            if responce.status_code != 200:
                raise Exception(self._objects.output.format("Wrong responce code ${{1}}$", responce.status_code))
            jsonData = responce.json()
            responceModels = jsonData.get("models")
            if not isinstance(responceModels, list) or len(responceModels) == 0:
                data = jsonData.get("data")
                if isinstance(data, list):
                    responceModels = []
                    for item in data:
                        if ("name" in item and len(item["name"])) or ("id" in item and len(item["id"])):
                            responceModels.append(item)

        except Exception as e:
            raise Exception( self._objects.output.format("Failed to toget info from url (${{1}}$): ${{2}}$", url, e) )

        if not isinstance(responceModels, list) or len(responceModels) == 0:
            raise Exception(self._objects.output.format("Failed to get the list of available models. Start ollama and pull the models. Responce: {${{1}}$}", jsonData))

        models = []

        for model in responceModels:
            name = model["id"] if "id" in model and len(model["id"]) else model["name"]
            models.append({
                "full-name": name,
                "name":      name.split(":")[0],
                "suffix":    name.split(":")[1] if len(name.split(":")) > 1 else "",
                "id":        model["digest"] if "digest" in model else "",
                "size":      model["size"] if "size" in model else "",
                "modified":  model["modified_at"] if "modified_at" in model else "",
                })

        return models


