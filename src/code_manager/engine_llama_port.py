import requests
import datetime
import time
import json


class EngineLlamaPort:
    def __init__(self, objects):
        self._objects = objects
    def start(self, data = None):
        self._selectUrl(data)
        pass
    def stop(self):
        pass
    def request(self):
        payload = {
            "messages": self._objects.handler.history,
            "stream": True,
            "chat_template_kwargs": {}
        }

        headers = {}

        if self._objects.options.client["llama_key"] != None:
            headers["Authorization"] = "Bearer " + self._objects.options.client["llama_key"]
 
        if self._objects.options.client["temperature"] != None:
            payload["temperature"] = self._objects.options.client["temperature"]
        if self._objects.options.client["num_predict"] != None:
            payload["max_tokens"] = self._objects.options.client["num_predict"]
        if self._objects.options.client["think"] != None:
            payload["chat_template_kwargs"]["enable_thinking"] = self._objects.options.client["think"]

        print(f"Current time: {str(datetime.datetime.now())}");
        printPayload = payload.copy()
        del printPayload["messages"]
        print(printPayload);

        return requests.post(self._objects.options.client["llama_host"] + "/v1/chat/completions", json=payload, stream=True, headers=headers, timeout=(10*60*60, 10*60*60))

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

    def _selectUrl(self, data = None):
        self._objects.output.writeDecorLine()
        self._objects.output.writeDecorLine("Enter the connection url")
        self._objects.output.writeDecorLine("The API key is specified after #")
        self._objects.output.writeDecorLine("Example: http://localhost:8080#MY_API_KEY")

        host = self._objects.options.client["llama_host"]
        userInput = self._objects.editor.simpleRead(host)
        items = userInput.split("#")

        self._objects.options.client["llama_host"] = items[0]
        if len(items) > 1:
            self._objects.options.client["llama_key"] = items[1]

        self._objects.output.print("")




