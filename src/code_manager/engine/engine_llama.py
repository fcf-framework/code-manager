import datetime
import time
import json

from .engine_multi_models_base import EngineMultiModelsBase
from ..debug import log

class EngineLlama(EngineMultiModelsBase):
    def __init__(self, objects):
        super().__init__(objects, "llama_host", "llama_key")
    def start(self, data = None):
        self.showUrlSelectDialog(data)
        self.showModelSelectDialog(data)
    def stop(self):
        pass
    def request(self):
        payload = {
            "messages": self._objects.handler.history,
            "stream": True,
            "chat_template_kwargs": {}
        }
 
        if self._objects.options.client["temperature"] != None:
            payload["temperature"] = self._objects.options.client["temperature"]
        if self._objects.options.client["num_predict"] != None and self._objects.options.client["num_predict"] > 0:
            payload["max_tokens"] = self._objects.options.client["num_predict"]
        if self._objects.options.client["think"] != None:
            payload["chat_template_kwargs"]["enable_thinking"] = self._objects.options.client["think"]
        if self._objects.options.model != None and len(self._objects.options.model):
            payload["model"] = self._objects.options.model

        print(f"Current time: {str(datetime.datetime.now())}");
        printPayload = payload.copy()
        del printPayload["messages"]
        print(printPayload);

        return self.query(self._objects.options.client["llama_host"] + "/v1/chat/completions", payload, True, True)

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
        output  = ""
        url     = self._objects.options.client["llama_host"]  + "/v1/models"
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
                        if "name" in item:
                            responceModels.append(item)

        except Exception as e:
            raise Exception( self._objects.output.format("Failed to toget info from url (${{1}}$): ${{2}}$", url, e) )

        if not isinstance(responceModels, list) or len(responceModels) == 0:
            raise Exception(self._objects.output.format("Failed to get the list of available models. Start ollama and pull the models. Responce: ${{1}}$", responce.json()))

        models = []

        for model in responceModels:
            models.append({
                "full-name": model["name"],
                "name":      model["name"].split(":")[0],
                "suffix":    model["name"].split(":")[1] if len(model["name"].split(":")) > 1 else "",
                "id":        model["digest"] if "digest" in model else "",
                "size":      model["size"] if "size" in model else "",
                "modified":  model["modified_at"] if "modified_at" in model else "",
                })

        return models


