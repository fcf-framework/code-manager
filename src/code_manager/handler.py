import traceback
import requests
import sys
import json
import argparse
import pathlib
import unittest
import subprocess
import os
import re

from .                     import file_operations
from .                     import command_parser
from .Output               import Output
from .actions.ClearAction  import ClearAction
from .actions.LsAction     import LsAction
from .actions.SaveAction   import SaveAction
from .actions.HGitAction   import HGitAction
from .actions.EchoAction   import EchoAction
from .actions.HelpAction   import HelpAction
from .actions.FilesAction  import FilesAction
from .actions.ClientAction import ClientAction
from .actions.DiffAction   import DiffAction
from .actions.ExecuteAction   import ExecuteAction



class Handler:
    def __init__(self, objects):
        self.objects = objects
        self.objects.handler = self
        self.options = objects.options
        self.history = []
        self.scriptHistory = []
        self.assistantHistoryBuffer = ""
        self.assistantScriptBuffer = []
        self.output         = Output()
        self.command_parser = command_parser.CommandParser(self.objects)
        self._helpAction    = HelpAction(self.objects)
        self._actions       = [
                ClearAction(self.objects),
                ClientAction(self.objects),
                LsAction(self.objects),
                FilesAction(self.objects),
                SaveAction(self.objects),
                HGitAction(self.objects),
                EchoAction(self.objects),
                ExecuteAction(self.objects),
                #DiffAction(self.objects),
                self._helpAction
                ]
    def getOption(self):
        return self.options
    def printHelp(self):
        self._helpAction.printHelp()
    def getActions(self):
        return self._actions
    def appendSystem(self, data):
        self.history.append(data)
    def processUserInput(self, content, state={}):
        result = {}
        result["noresponce"] = False
        result["quit"] = False
        state["quit"] = False
        scriptBlock   = self.command_parser.parse(content)
        scriptBlock   = self.command_parser.resolve(scriptBlock, self.scriptHistory)
        actionBlocks  = self.command_parser.actions(scriptBlock)
        for block in actionBlocks:
            action = None
            for action in self._actions:
                if action.name() == block["tag"]:
                    action.sendAction(block)
                    if action.noresponce() == True:
                        result["noresponce"] = True
                    if action.quit() == True:
                        state["quit"] = True
                        result["quit"] = True
                    break
        buildResult   = self.command_parser.build(scriptBlock, True)
        contentResult = buildResult["content"]

        for block in actionBlocks:
            action = None
            for action in self._actions:
                if action.name() == block["tag"]:
                    action.sendActionL2(block, self.history, contentResult)
                    if action.noresponce() == True:
                        result["noresponce"] = True
                    if action.quit() == True:
                        state["quit"] = True
                        result["quit"] = True
                    break

        result["script"]  = scriptBlock
        result["content"] = contentResult
        result["nosend"]  = buildResult["nosend"]
        return result

    def appendSelf(self, data, state={}):
        result = {
            "contentSize": 0,
            "totalContentSize": 0,
            "continue": True,
            "send_history": [],
        }
        userInput = self.processUserInput(data["content"], state)
        result["contentSize"] = len(userInput["content"].encode("utf-8"))
        result["totalContentSize"] = len(userInput["content"].encode("utf-8"))
        result["send_history"] = self.history.copy();
        result["send_history"].append({
                                        "role": "user",
                                        "content": userInput["content"]
                                        });

        for item in self.history:
            result["totalContentSize"] += len(item["content"].encode("utf-8"))

        if userInput["quit"] == True:
            result["continue"] = False
            return result

        if userInput["nosend"] == True:
            result["continue"] = False
            return result

        if userInput["noresponce"] == True:
            result["continue"] = False
            return result

        data["content"] = userInput["content"]
        self.scriptHistory.extend(userInput["script"])
        self.history.append(data)
        #self.history.extend([{"role": "system", "content": self.objects.options.get("prompts.start")}])
        return result
    def appendAssistant(self, data):
        self.assistantHistoryBuffer += data["content"];
    def complateAssistant(self):
        self.history.extend([{"role": "assistant", "content": self.assistantHistoryBuffer}])
        self.assistantScriptBuffer = self.command_parser.parse(self.assistantHistoryBuffer)
        self.scriptHistory.extend(self.assistantScriptBuffer)
        self.assistantHistoryBuffer = ""

        elements =  self.command_parser.actionsByTags(self.assistantScriptBuffer, ["clipboard"])
        clipboardString = ""
        for el in elements:
            buffer = el["content"].strip()
            if len(buffer):
                clipboardString = buffer
        if clipboardString != "":
            process = subprocess.Popen(['xclip', '-selection', 'clipboard'], stdin=subprocess.PIPE)
            process.communicate(input=clipboardString.encode('utf-8'))

    def clearHistory(self):
        self.history = []
        self.scriptHistory = []
        self.assistantHistoryBuffer = ""
        self.assistantScriptBuffer = []

        self.objects.handler.appendSystem({"role": "system", "content": self.objects.options.prompts["system_behavior"]})
        self.objects.handler.appendSystem({"role": "system", "content": self.objects.options.prompts["system_logic"]})
        for key, value in self.objects.options.prompts.items():
            if key != "system_logic" and key != "system_behavior":
                self.objects.handler.appendSystem({"role": "system", "content": value})


    def clearAssistant(self):
        self.assistantHistoryBuffer = ""

