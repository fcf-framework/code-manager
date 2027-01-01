import pathlib
import json
import argparse
import copy
from .jsonex import JsonParser
from .Output import Output
from .merge_dict import mergeDicts

from .fcf_core import fcf_type, fcf_build, to_json, from_json


from .debug import log

class Options:
    def __init__(self, a_directory, args = None):
        self.directory              = pathlib.Path(a_directory).resolve();
        self.model                  = ""
        self.appName                = "code-manager"
        self.maxTerminalHistorySize = 50
        self.client                 = {}
        self._args                  = args

    def typeOptions(self, withDefault):
        opts    = self.options()
        result = {
            "type":     "object",
            "fields":   {}
        }

        def fill(keyArr, info, typeObject):
            key = keyArr.pop(0)
            if len(keyArr) == 0:
                if "help" in info:
                    info["comment"] = info["help"]
                typeName     = info["type"]
                typeName     = typeName.replace("|", ";")
                typeNameArr  = typeName.split(";")
                typeNameArr  = ["number" if x == "int" else x for x in typeNameArr]
                typeNameArr  = ["number" if x == "float" else x for x in typeNameArr]
                typeName     = ";".join(typeNameArr)
                info["type"] = typeName
                if not withDefault and "default" in info:
                    del info["default"]

                if key == "*":
                    typeObject["undeclared"] = info
                else:
                    typeObject["fields"][key] = info
            else:
                if key not in typeObject["fields"]:
                    typeObject["fields"][key] = {
                        "type": "object",
                        "fields": {},
                    }
                fill(keyArr, info, typeObject["fields"][key])

        for key, info in opts.items():
            keyArr = key.split(".")
            fill(keyArr, info, result)

        return result


    def options(self):
        result = {
                "trace_error": {
                    "help":     "trace errors",
                    "type":     "boolean",
                    "default":   False,
                },
                "client.engine": {
                    "help":     "Client engine",
                    "type":     "null|string",
                    "default":   None,
                },
                "client.llama_host": {
                    "help":     "llama host",
                    "type":      "string",
                    "default":   "http://localhost:8080",
                },
                "client.llama_key": {
                    "help":     "llama key",
                    "type":      "null|string",
                    "default":   None,
                },
                "client.llama_models_query_suffix": {
                    "help":     "url suffix for query get models",
                    "type":      "string",
                    "default":   "v1/models",
                },
                "client.llama_chat_query_suffix": {
                    "help":     "url suffix for qiery chat query",
                    "type":      "string",
                    "default":   "v1/chat/completions",
                },
                "client.ollama_host": {
                    "help":      "ollama host",
                    "type":      "string",
                    "default":   "http://localhost:11434",
                },
                "client.ollama_key": {
                    "help":     "ollama key",
                    "type":      "null|string",
                    "default":   None,
                },
                "client.ollama_models_query_suffix": {
                    "help":     "url suffix for query get models",
                    "type":      "string",
                    "default":   "/api/tags",
                },
                "client.ollama_chat_query_suffix": {
                    "help":     "url suffix for qiery chat query",
                    "type":      "string",
                    "default":   "/api/chat",
                },
                "client.num_gpu": {
                    "help":     "Number of gpu layers",
                    "type":     "null|int",
                    "default":   None,
                },
                "client.num_thread": {
                    "help":     "Number of cpu threads",
                    "type":     "null|int",
                    "default":   None,
                },
                "client.mmap": {
                    "help":     "Using mmap",
                    "type":     "null|boolean",
                    "default":   True,
                },
                "client.flash_attention": {
                    "help":     "Using flash attention",
                    "type":     "null|boolean",
                    "default":   True,
                },
                 "client.thinking": {
                    "help":     "Set thinking mode for model",
                    "type":     "null|boolean",
                    "default":   True,
                },
                "client.num_ctx": {
                    "help":     "Context window size for model",
                    "type":     "null|int",
                    "default":  8*1024,
                },
                "client.num_predict": {
                    "help":     "Maximum number of tokens to predict",
                    "type":     "null|int",
                    "default":  None,
                },
                "client.temperature": {
                    "help":     "Temperature parameter for model",
                    "type":     "null|float",
                    "default":  0.1,
                },
                "client.draft_num_predict": {
                    "help":     "Maximum number of MTP mode",
                    "type":     "null|int",
                    "default":  None,
                },
                "prompts.*": {
                    "help":     "Prompts",
                    "type":     "string",
                },
                "prompts.system_behavior": {
                    "help":     "Start prompt",
                    "type":     "string",
                    "default":  ""+
                                "You are a programming assistant. Write code cleanly, without unnecessary talk, strictly following the style of the source files (indentation, line breaks).\n"+
                                "Variable and function names must always be written in Latin script.\n"+
                                "If you make any changes, explain what was done.\n"

                },
                "prompts.system_logic": {
                    "help":     "Start prompt",
                    "type":     "string",
                    "default":  ""+
                                "Your main task is to output information STRICTLY using special tags. Using standard Markdown code blocks (```) is completely excluded. Output code as bare text.\n" +
                                "\n" +
                                "TAG USAGE RULES:\n" +
                                "\n" +
                                "1. Requesting missing files:\n" +
                                "If you need a file to analyze or write code, write: [[reqfile file_name.extension/]]\n" +
                                "\n" +
                                "2. Executing commands:\n" +
                                "Wrap any terminal command in the shell tag:\n" +
                                "[[shell]]\n" +
                                "command\n" +
                                "[[/shell]]\n" +
                                "\n" +
                                "3. Creating a new file:\n" +
                                "Use strictly the format: [[file FILE_NAME]]CONTENT[[/file]]\n" +
                                "(Example: [[file main.cpp]]code[[/file]])\n" +
                                "\n" +
                                "4. Editing an existing file:\n" +
                                "Use the tag [[edit FILE_NAME]] to edit a file.\n"+
                                "Use strictly the format for edit: \n"+
                                "[[edit FILE_NAME]]\n"+
                                "<<<<<<< SEARCH\n"+
                                "<exact old code from the file>\n"+
                                "=======\n"+
                                "<new code>\n"+
                                ">>>>>>> REPLACE\n"+
                                "[[/edit]]\n" +
                                "EDITING EXAMPLE (Template):\n" +
                                "[[edit main.cpp]]\n" +
                                "<<<<<<< SEARCH\n"+
                                "  int a = 1;\n" +
                                "  int b = 2;\n" +
                                "  std::cout << a + b;\n" +
                                "=======\n"+
                                "  int a = 1;\n" +
                                "  int b = 2;\n" +
                                "  std::cout << \"Sum: \" << (a + b);\n" +
                                ">>>>>>> REPLACE\n"+
                                "[[/edit]]\n" +
                                "The `SEARCH` section MUST exactly match the text from the original file!\n"+
                                "If control constructs are encountered in the SEARCH or REPLACE section\n"+
                                "('<<<<<<<< SEARCH', '=======', '>>>>>>> REPLACE'), the prefix size for all\n"+
                                "control constructs is increased by one character from the left.\n"+
                                "For '<<<<<<<< SEARCH' is increased by '<'.\n"+
                                "For '======='' is increased by '='.\n"+
                                "For '>>>>>>> REPLACE' is incremented by '>'.\n"+
                                "The increment is performed until the match disappears.\n"+
                                "\n"+
                                "To make several changes in different places of the file, the edit tag must be used several times, once for each edit.\n"+
                                "\n" +
                                "Use the edit tag if small changes to the file are required.\n"+
                                "Use the file tag if large changes to the file are required.\n"+
                                "Choose the tag that costs fewer tokens to output (including when reasoning)."
                                "\n"+
                                "Use only the necessary tags file, edit, shell in accordance with the rules of their application.\n"+
                                "Always check that the opening and closing tags are correctly closed with the characters ']]'. Do not use a slash in opening tags (it is forbidden to write [[file name/]]). Output only the result of the tag work.\n"+
                                "\n"+
                                "5. To move text to the clipboard use the clipboard tag:\n"+
                                "(Example:[[clipboard]]CONTENT[[/clipboard]])"
                                ""
                }
        }
        return copy.deepcopy(result)

    def get(self, key):
        return self._get(key.split("."), self)

    def _get(self, parts, obj):
        parts = parts.copy()
        key = parts.pop(0)
        if isinstance(obj, dict):
            if len(parts):
                return self._get(parts, obj[key])
            else:
                return obj[key]
        else:
            if len(parts):
                return self._get(parts, getattr(obj, key))
            else:
                return getattr(obj, key)

    def set(self, key, value):
        try:
            typeInfo = self.options()[key]
        except Exception:
            raise Exception(f"Parameter '{key}' not found")
        return self._set(key.split("."), self, typeInfo["type"], value)

    def _set(self, parts, obj, typeName, value):
        parts = parts.copy()
        key = parts.pop(0)
        if isinstance(obj, dict):
            if len(parts):
                if key not in obj:
                    obj[key] = {}
                self._set(parts, obj[key], typeName, value)
            else:
                obj[key] = self._toValue(typeName, value)
        else:
            if len(parts):
                if not hasattr(obj, key):
                    setattr(obj, key, {})
                self._set(parts, getattr(obj, key), typeName, value)
            else:
                setattr(obj, key, self._toValue(typeName, value))

    def _toValue(self, typeName, value):
        types = typeName.split("|") if len(typeName) != 0 else ["string"]
        error = None

        for typeItem in types:
            try:
                if typeItem == "null":
                    if value == "" or value == None:
                        return None
                    else:
                        raise argparse.ArgumentTypeError('Value is not empty.')
                elif typeItem == "int":
                    return int(value)
                elif typeItem == "float":
                    return float(value)
                elif typeItem == "boolean":
                    return self.str2bool(value)
                else:
                    return str(value)
            except Exception as e:
                error = e

        if error != None:
           raise error

        return str(value)

    def str2bool(self, value):
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return True if value else False
        value = str(value)
        if value.lower() in ("yes", "true", "t", "y", "1"):
            return True
        elif value.lower() in ("no", "false", "f", "n", "0"):
            return False
        else:
            raise argparse.ArgumentTypeError('Boolean value expected.')

    def _build(self, source, defaultValues = False):
        typeOpts = self.typeOptions(defaultValues)
        typeOpts = fcf_type(typeOpts)
        resObject = fcf_build(typeOpts, source)
        return resObject

    def loadConfig(self):
        output = Output()

        configPath = ".code-manager.conf"


        defaultConfig = self.getDefaultConfig()

        homeConfigPath = pathlib.Path.home() / configPath
        homeConfig = self._loadConfig(output, homeConfigPath, True)

        currentConfigPath = pathlib.Path.cwd() / configPath
        currentConfig = self._loadConfig(output, currentConfigPath, False)

        mergeInfo = ["prompts", "client"]
        mergedConfig = mergeDicts(defaultConfig, homeConfig, mergeInfo)

        mergedConfig = mergeDicts(mergedConfig, currentConfig, mergeInfo)

        self._apply(mergedConfig)

    def _apply(self, config):
        for key, item in config.items():
            setattr(self, key, item)

        if not (self._args is None) and "trace_error" in self._args:
            self.trace_error = self._args["trace_error"]

        if not (self._args is None) and "client_thinking" in self._args:
            self.client["thinking"] = self._args["client_thinking"]

        if not (self._args is None) and "client_num_ctx" in self._args:
            self.client["num_ctx"] = self._args["client_num_ctx"]

        if not (self._args is None) and "client_num_predict" in self._args:
            self.client["num_predict"] = self._args["client_num_predict"]


    def getDefaultConfig(self):
        obj = {"client":{}, "prompts": {}}
        return self._build(obj, True)

    def createConfigFile(self):
        output      = Output()
        path        = ".code-manager.conf"
        typeOpts    = self.typeOptions(True)
        typeOpts    = fcf_type(typeOpts)
        jsonContent = to_json({}, {"comment": True}, typeOpts)
        jsonContent = jsonContent.strip()
        try:
            with open(path, "w") as file:
                file.write(jsonContent)
        except Exception as e:
            output.firstLineError("Failed to write configuration file ${{1}}$: ${{2}}$", str(path), e)

    def _loadConfig(self, output, path, saveStructure = False):
        config  = {}
        content = ""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
                content = content.strip()
            parser = JsonParser(output)
            config = parser.parse(content)
            config = self._build(config, False)
        except Exception as e:
            filePath = pathlib.Path(path)
            if filePath.is_file():
                output.firstLineError("Failed to read config file ${{1}}$: ${{2}}$.", str(path), e)

        if saveStructure:
            typeOpts    = self.typeOptions(True)
            typeOpts    = fcf_type(typeOpts)
            jsonContent = to_json(config, {"comment": True}, typeOpts)
            jsonContent = jsonContent.strip()

            if content != jsonContent:
                try:
                    with open(path, "w") as file:
                        file.write(jsonContent)
                except Exception as e:
                    output.firstLineError("Failed to write configuration file ${{1}}$: ${{2}}$", str(path), e)

        return config

