from .engine_ollama     import EngineOllama
from .engine_llama_port import EngineLlamaPort

class Engines:
    def __init__(self, objects):
        self.objects = objects
        self._engines = {}
        self._engines["ollama"]     = EngineOllama
        self._engines["llama_port"] = EngineLlamaPort
        self._engine = None

    def engines(self):
        return [["ollama", "ollama"], ["llama_port", "llama"]];

    def setCurrent(self, engine):
        engines = self.engines()
        index = next((i for i, item in enumerate(engines) if item[0] == engine), None)
        if index is None:
            raise Exception(f"Engine '{engine}'  not found")
        if self._engine is not None:
            self._engine.stop()
        self._engine = self._engines[engine](self.objects)
        self._engine.start()

    def getCurrent(self):
        return self._engine


