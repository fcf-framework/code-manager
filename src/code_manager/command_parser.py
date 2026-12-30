import re
import unittest
import os
from code_manager import file_operations
from code_manager import options
from code_manager import Output
from code_manager import objects
from .debug import log

class CommandParser:
    def __init__(self, objects):
        self._objects = objects

    def parse(self, string):
        reg1=re.compile(r"(?<!\\)\[\[")
        reg2=re.compile(r"(?<!\\)\]\]")
        regTag=re.compile(r"\s*([^\s\]/]+)")
        regCloseBlockBegin=re.compile(r"(?<!\\)\[\[/")
        l=len(string)
        i = 0
        r=[]
        while i < l:
            m1 = reg1.search(string, pos=i)
            if m1:
                m2 = reg2.search(string, pos=m1.end())
                r.append({
                    "type":    "text",
                    "tag":     "",
                    "param":   "",
                    "params":   [],
                    "args":     {},
                    "content": self._unslash( string[i: m1.start() if m2 else len(string)] ),
                    "closed":  False
                })
                if m2:
                    mTag = regTag.match(string, pos=m1.end())
                    if not mTag:
                        r[-1]["content"] += string[m1.start():m1.end()]
                        i = m1.end()
                        continue
                    tag = mTag.group(1)
                    params = self._parseParams(string, mTag.end(1))
                    if params["err"]:
                        r[-1]["content"] += string[m1.start():m1.end()]
                        i = m1.end()
                        continue
                    content = ""
                    blockEnd = params["end"]
                    if params["closed"]:
                        breadMainLoop = False
                        currentPos=i
                        while not breadMainLoop:
                            mEndBegin = regCloseBlockBegin.search(string, pos=currentPos)
                            if not mEndBegin:
                                breadMainLoop = True
                                continue
                            mEndTag = regTag.match(string, pos=mEndBegin.end())
                            if not mEndTag:
                                breadMainLoop = True
                                continue
                            if tag != mEndTag.group(1):
                                currentPos = mEndTag.end(1)
                                continue
                            paramsEnd = self._parseParams(string, mEndTag.end(1))
                            if paramsEnd["err"]:
                                breadMainLoop = True
                                continue
                            content = string[params["end"]: mEndBegin.start()]
                            blockEnd = paramsEnd["end"]
                            break;
                        if breadMainLoop:
                            r[-1]["content"] += string[m1.start():m1.end()]
                            i = m1.end()
                            continue;

                    firstValidParam = ""
                    if params["params"]:
                        for param in params["params"]:
                            if not param.startswith("--"):
                                firstValidParam = param
                                break

                    r.append({
                        "type":    "block",
                        "tag":     tag,
                        "param":   firstValidParam,
                        "params":  params["params"],
                        "args":    params["args"],
                        "content": content,
                        "closed":  params["closed"]
                    })
                    i = blockEnd
                    continue
                else:
                    r[-1]["content"] += string[m1.start():m1.end()]
                    i = m1.end()
                    continue
                i = m2.end() if m2 else len(string)
            else:
                r.append({
                    "type":    "text",
                    "tag":     "",
                    "param":   "",
                    "params":  [],
                    "args":    {},
                    "content": self._unslash( string[i:] ),
                    "closed":  False
                })
                break;
        return r

    def actions(self, data):
        result = []
        for item in data:
            if item["type"] == "block":
                result.append(item)
        return result

    def actionsByTags(self, data, tags):
        result = []
        for item in data:
            if item["type"] == "block" and item["tag"] in tags:
                result.append(item)
        return result

    def build(self, data, a_load_file: bool = False):
        lines = []
        nosend = False
        for item in data:
            if item["type"] == "text":
                lines.append(item["content"])
            elif item["type"] == "block":
                content = item["content"]
                expand = False
                if "--nosend" in item["params"]:
                    nosend = True
                if a_load_file and item["tag"] == "file" and item["param"]:
                    fileName = item["param"]
                    if not content or content.isspace():
                        try:
                            with open(file_operations.resolvePath(self._objects.options, fileName), "r", encoding="utf-8") as f:
                                content = f.read()
                                expand = True
                        except Exception as e:
                            raise Exception( self._objects.output.format("Error loading file '${{1}}$': ${{2}}$", fileName, e) )
                if "notag" in item and item["notag"]:
                    block = item["content"]
                elif item["closed"] or (a_load_file and item["tag"] == "file" and expand):
                    block = f"[[{item['tag']} {item['param']}]]\n{content}\n[[/{item['tag']}]]"
                else:
                    block = f"[[{item['tag']} {item['param']}/]]"
                lines.append(block)

        result = {}
        result["content"] = "".join(lines)
        result["nosend"] = nosend
        return result

    def resolve(self, input, history):
        for i, item in enumerate(input):
            if item["type"] == "block" and item["param"].startswith("$"):
                try:
                    target_index = int(item["param"][1:]) - 1
                    current_stack_idx = 0
                    found = False

                    for j in range(i - 1, -1, -1):
                        h_item = input[j]
                        if h_item["type"] == "block" and h_item["tag"] == item["tag"]:
                            if current_stack_idx == target_index:
                                item["param"] = h_item["param"]
                                found = True
                                break
                            current_stack_idx += 1

                    if found: continue

                    for h_item in reversed(history):
                        if h_item["type"] == "block" and h_item["tag"] == item["tag"]:
                            if current_stack_idx == target_index:
                                item["param"] = h_item["param"]
                                found = True
                                break
                            current_stack_idx += 1
                except ValueError:
                    continue
        return input

    def _unslash(self, text):
        return text.replace(r"\[[", "[[")

    def _parseParams(self, string, index):
        reg=re.compile(r'\s*(\-[^\s"=]*\s*=\s*"(?:\\.|[^"])*"|\-[^\s"=]*\s*=\s*[^\s]*|"(?:\\.|[^"])*"|/\]\]|\]\]|(?:(?!/\]\])(?!\]\])\S)+)')
        result={"params": [], "end": index, "err": False, "closed": True, "args": {}}
        l = len(string)
        while index < l:
            m = reg.match(string, pos=index)
            if m:
                param_str = m.group(1).strip()
                offset = 0

                suffix1 = param_str[-3:]
                suffix2 = param_str[-2:]
                if len(param_str) > 3 and suffix1 == "/]]":
                    param_str = param_str[:-3]
                    offset = 3
                elif len(param_str) > 2 and suffix2 == "]]" and param_str != "/]]":
                    param_str = param_str[:-2]
                    offset = 2

                if param_str == "/]]":
                    result["closed"] = False
                    index=m.end()
                    break
                if param_str == "]]":
                    index=m.end()
                    break
                if len(param_str) >= 2 and param_str[0] == "-" and "=" in param_str:
                    key, value = param_str.split("=", 1)
                    key=key.strip()
                    value=value.strip()
                    if len(value) >= 2 and value[0] == "\"" and value[-1] == "\"":
                        value = value[1:-1]
                    self._appendPair(result, key, value)
                elif len(param_str) >= 2 and param_str[0] == "\"" and param_str[-1] == "\"":
                    result["params"].append(param_str[1:-1])
                else:
                    result["params"].append(param_str)
                index = m.end() - offset
            else:
                result["err"] = True
                break;
        result["end"] = index
        return result
    def _appendPair(self, data, key, value):
        key = key.strip()
        if not (key in data["args"]):
            data["args"][key] = []
        data["args"][key].append(value);

class TestCommandParser(unittest.TestCase):
    def setUp(self):
        self._objects         = objects.Objects()
        self._objects.output  = Output.Output()
        self._objects.options = options.Options(".", "qwen3.5")
        self.cp = CommandParser(self._objects)
        self._cacheDir  = os.path.join(os.getcwd(), "test_cache")
        os.makedirs(self._cacheDir, exist_ok=True)
        self.test_file = os.path.join(self._cacheDir, "test_item.txt")
        with open(self.test_file, "w", encoding="utf-8") as f:
            f.write("file content")


    def tearDown(self):
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_parse(self):
        res = self.cp.parse("hello [[file t.txt/]]")
        self.assertEqual(res[0]["content"], "hello ")
        self.assertEqual(res[1]["tag"], "file")
        self.assertFalse(res[1]["closed"])

    def test_build_load_file(self):
        data = [{"type": "block", "tag": "file", "param": self.test_file, "params": {}, "content": "", "closed": False}]
        res = self.cp.build(data, a_load_file=True)
        self.assertIn("file content", res["content"])

    def test_resolve_stack(self):
        history = [{"type": "block", "tag": "file", "param": "history.txt", "content": "", "closed": True}]
        inp = [
            {"type": "block", "tag": "file", "param": "local.txt", "content": "", "closed": True},
            {"type": "block", "tag": "file", "param": "$1", "content": "", "closed": False},
            {"type": "block", "tag": "file", "param": "$3", "content": "", "closed": False}
        ]
        resolved = self.cp.resolve(inp, history)
        self.assertEqual(resolved[1]["param"], "local.txt")
        self.assertEqual(resolved[2]["param"], "history.txt")

    def test_resolve_stack_001(self):
        history = [{"type": "block", "tag": "file", "param": "history.txt", "content": "", "closed": True}]
        inp = [
            {"type": "block", "tag": "file", "param": "local.txt", "content": "", "closed": True},
            {"type": "block", "tag": "file", "param": "$1", "content": "", "closed": False},
            {"type": "block", "tag": "reqfile", "param": "file.txt", "content": "", "closed": False},
            {"type": "block", "tag": "file", "param": "$1", "content": "", "closed": False}
        ]
        resolved = self.cp.resolve(inp, history)
        self.assertEqual(resolved[1]["param"], "local.txt")
        self.assertEqual(resolved[3]["param"], "local.txt")

    def test_parse_params_with_equals(self):
        res = self.cp.parse("[[file t.txt key=value/]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["params"], ["t.txt", "key=value"])
        self.assertEqual("key" in res[1]["args"], False)


    def test_parse_params_with_equals_002(self):
        res = self.cp.parse("[[file t.txt --key=value/]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(len(res[1]["args"]["--key"]), 1)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")


    def test_parse_params_with_equals_003(self):
        res = self.cp.parse("[[file t.txt --key=value1 --key=value2/]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(len(res[1]["args"]["--key"]), 2)
        self.assertEqual(res[1]["args"]["--key"][0], "value1")
        self.assertEqual(res[1]["args"]["--key"][1], "value2")

    def test_parse_params_multiple_equals(self):
        res = self.cp.parse("[[file t.txt key1=val1 key2=val2/]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["params"], ["t.txt", "key1=val1", "key2=val2"])
        self.assertEqual("key1" in res[1]["args"], False)
        self.assertEqual("key2" in res[1]["args"], False)

    def test_parse_params_with_spaces(self):
        res = self.cp.parse("[[file t.txt --key = value /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_001(self):
        res = self.cp.parse("[[file t.txt --key= value /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_002(self):
        res = self.cp.parse("[[file t.txt --key =value /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_003(self):
        res = self.cp.parse("[[file t.txt --key= \"value\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_004(self):
        res = self.cp.parse("[[file t.txt key = \"value\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["key"][0], "value")

    def test_parse_params_with_spaces_004(self):
        res = self.cp.parse("[[file t.txt --key = \"value\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_005(self):
        res = self.cp.parse("[[file t.txt --key= \"value\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_006(self):
        res = self.cp.parse("[[file t.txt --key =\"value\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value")

    def test_parse_params_with_spaces_007(self):
        res = self.cp.parse("[[file t.txt --key =\"value 1\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value 1")

    def test_parse_params_with_spaces_008(self):
        res = self.cp.parse("[[file t.txt --key=\"value 1\" /]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertEqual(res[1]["args"]["--key"][0], "value 1")

    def test_parse_params_mixed(self):
        res = self.cp.parse("[[file t.txt param1 val1 --key=val/]]")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["tag"], "file")
        self.assertIn("param1", res[1]["params"])
        self.assertEqual(res[1]["params"][1], "param1")
        self.assertEqual(res[1]["args"]["--key"][0], "val")
