#!/usr/bin/env python3

# Dependencies
# pip install tiktoken


# OLLAMA_NUM_PARALLEL=1

import os
import sys

script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
script_dir = os.path.join(script_dir, "cache")
os.environ["TIKTOKEN_CACHE_DIR"] = script_dir
os.makedirs(script_dir, exist_ok=True)

import traceback
import requests
import sys
import json
import argparse
import pathlib
import unittest
import pprint
import subprocess
import os
import re
import tiktoken
import math
from code_manager.objects import Objects
from code_manager import file_operations
from code_manager import command_parser
from code_manager import options
from code_manager.engines import Engines
from code_manager import Output
from code_manager import ceditor
from code_manager import cmceditor
from code_manager.handler import Handler
from code_manager import jsonex
from code_manager import input_history
from code_manager import merge_dict

import datetime
import time
from code_manager.debug import log


def append_text_to_file(file_path, text_to_append):
    now = datetime.datetime.now()
    try:
        with open(file_path, 'a') as file:
            file.write(str(now) + ": " + text_to_append + '\n')
    except Exception as e:
        print(f"Error: {e}", flush=True)
def log(text):
    append_text_to_file("log.txt", text)


def chatLoop(objects):
    objects.output.print("Starting Code Manager ...")
    objects.output.print("")

    history = input_history.InputHistory(objects)
    try:
        history.initialize()
    except Exception as e:
        objects.output.firstLineError("Error initializing command history: ${{1}}$", e)
        objects.output.error("")
        if objects.options.traceError:
            traceback.print_exc()

    customHistory = input_history.InputHistory(objects, "custom_history")
    try:
        customHistory.initialize()
    except Exception as e:
        objects.output.firstLineError("Error initializing command history: ${{1}}$", e)
        objects.output.error("")
        if objects.options.traceError:
            traceback.print_exc()

    objects.editor = cmceditor.CMCEditor(objects, history, customHistory)

    objects.handler.appendSystem({"role": "system", "content": objects.options.prompts["start"]})

    try:
        uiinf = objects.handler.processUserInput("[[client --init --select-engine/]]")
        if uiinf["quit"]:
            objects.output.printUserExit(False)
            return
    except KeyboardInterrupt:
        objects.output.printUserExit()
        return
    except Exception as e:
        objects.output.firstLineError("An error occurred while selecting the default model: ${{1}}$", e)
        if objects.options.traceError:
            traceback.print_exc()
        return

    objects.handler.printHelp()

    escData = {}
    backInput = ""

    requestTokenizeCount = -1

    while True:
        try:
            objects.output.print("")
            #objects.output.writeFullInputPrefix()
            escData["save-custom-history"]  = False
            escData["custom-history-index"] = -1
            escData["custom-history"]       = customHistory
            user_input = objects.editor.read()
            #user_input = objects.editor.read(buffer=backInput)
            #backInput  = ""
            if objects.editor.quit():
                objects.output.printUserExit(True)
                break;

            if escData["save-custom-history"]:
                objects.output.print("")
                objects.output.print("")
                objects.output.writeDecorLine()
                objects.output.writeDecorLine("Saving command to personal buffer")
                objects.output.writeDecorLine("Enter a name for saving")
                customHistoryItemName = objects.editor.simpleRead()
                if objects.editor.quit():
                    objects.output.printUserExit(True)
                    break;
                objects.output.print("")
                objects.output.print("")
                objects.output.print("Command saved successfully")
                customHistoryItem = {"content": user_input, "name": customHistoryItemName}
                customHistory.saveHistory( [ {"content": user_input, "name": customHistoryItemName} ])
                customHistoryList = customHistory.getHistory()
                customHistoryList.insert(0, customHistoryItem)
                customHistory.setHistory(customHistoryList)
                #backInput = user_input
                continue

            #diffHistoryElements = objects.editor.getNewHistory(True, True)
            #if len(diffHistoryElements):
            #    history.saveHistory( diffHistoryElements )

            appendState = objects.handler.appendSelf({"role": "user", "content": user_input})

            objects.output.print("___________________________________________________")
            objects.output.print("Request: " + str(appendState["contentSize"]) + " bytes; Request+history:" + str(appendState["totalContentSize"]))

            fullText = ""
            for element in appendState["send_history"]:
                fullText += f"{element['role']}\n\n{element['content']}"
            tiktokenEncoding = tiktoken.get_encoding("o200k_base")
            tockenSize = len(tiktokenEncoding.encode(fullText, allowed_special="all"))
            tockenSize = int(tockenSize*1.2)

            #tockenSize = 0

            objects.output.print("Preliminary token count: " + str(tockenSize))

            objects.output.print("")

            if not appendState["continue"]:
                continue

            objects.output.print("")
            objects.output.print("Thinking...")

            startTime = time.perf_counter()
            firstTokenTime = False
            responceTokenizeCount = 0
            contentTokenizeCount = 0
            lastMode             = 0;
            try:
                response = objects.engines.getCurrent().request();

                if response.status_code != 200:
                    objects.output.error("Ollama status error (Code: ${{1}}$): ${{2}}$", response.status_code, response.text)
                    continue

                emptyContent = True
                for chunk in response.iter_lines():
                    if chunk:
                        try:
                            data = objects.engines.getCurrent().chunk(chunk);

                            if data is None:
                                continue

                            content = data.get("message", {}).get("content", "")
                            think   = data.get("message", {}).get("thinking", "")

                            if len(content):
                                if lastMode != 0 and lastMode != 1:
                                    sys.stdout.write("\n")
                                sys.stdout.write(content)
                                sys.stdout.flush()
                                lastMode = 1
                            elif len(think):
                                if lastMode != 0 and lastMode != 2:
                                    sys.stdout.write("\n")
                                graySection = objects.editor.graySection()
                                with graySection:
                                    sys.stdout.write(think)
                                    sys.stdout.flush()
                                lastMode = 2


                            objects.handler.appendAssistant({"role": "assistant", "content": content})

                            if not firstTokenTime:
                                firstTokenTime = time.perf_counter()

                            if emptyContent and len(content):
                                emptyContent = False

                            if len(content):
                                contentTokenizeCount += 1

                            responceTokenizeCount += 1

                            if data.get("done"):
                                requestTokenizeCount = data.get("prompt_eval_count", 0)
                                break

                        except json.JSONDecodeError:
                            raise Exception("Error reading JSON format")
                if emptyContent:
                    raise Exception("The model returned an empty response. Check the Ollama logs or the availability of free memory.")
                objects.handler.complateAssistant()
            except requests.exceptions.ReadTimeout:
                objects.handler.clearAssistant()
                objects.output.error("")
                objects.output.error("The waiting time for the server(ollama serve) has been exceeded.")
            except TimeoutError:
                objects.handler.clearAssistant()
                objects.output.error("")
                objects.output.error("The waiting time for the server(ollama serve) has been exceeded.")
            except requests.exceptions.ConnectionError:
                objects.handler.clearAssistant()
                objects.output.error("")
                objects.output.error("Connection error to Ollama. Make sure the service is running (ollama serve).")

            sys.stdout.write("\n")

            if requestTokenizeCount != -1:
                objects.output.print("___________________________________________________")
                objects.output.print("Request made           : " + str(requestTokenizeCount) + " tokens")
                objects.output.print("Response made          : " + str(responceTokenizeCount) + " tokens")
                #objects.output.print("Response made (content): " + str(contentTokenizeCount) + " tokens")
                endTime = time.perf_counter()
                duration = round(endTime - startTime)
                objects.output.print("Response time: " + str(math.floor(duration/60)) + " min " + str(duration%60) + " sec")
                firstTokenDuration = 0
                if firstTokenTime != 0:
                    firstTokenDuration = round(firstTokenTime - startTime, 2)
                objects.output.print("First token: " + str(firstTokenDuration) + " sec")
                feq = responceTokenizeCount/max(duration - firstTokenDuration, 0.01)
                feq = round(feq, 2)
                objects.output.print("Speed: " + str(feq) + " tok/sec (Without waiting for the first token)")
                requestTokenizeCount = -1


        except KeyboardInterrupt:
            objects.output.printUserExit()
            break
        except Exception as e:
            objects.output.error("")
            objects.output.error("An error occurred: ${{1}}$",e)
            if objects.options.traceError:
                traceback.print_exc()

def str2bool(v):
    if isinstance(v, bool):
        return v
    if v.lower() in ('yes', 'true', 't', 'y', '1'):
        return True
    elif v.lower() in ('no', 'false', 'f', 'n', '0'):
        return False
    else:
        raise argparse.ArgumentTypeError('Boolean value expected.')

def main():
    defaultOptions = options.Options("")

    parser = argparse.ArgumentParser(description="code-manager.py [OPTIONS]")
    parser.add_argument("-d", "--directory", help="Current directory", default=".")
    parser.add_argument("-m", "--model", help="Model", default=argparse.SUPPRESS)
    parser.add_argument("--client-num-ctx", type=int, help="Context window size (default: " + str(defaultOptions.getDefaultConfig()["client"]["num_ctx"]) + ")", default=argparse.SUPPRESS)
    parser.add_argument("--client-num-predict", type=int, help="Maximum number of tokens to predict (default: " + str(defaultOptions.getDefaultConfig()["client"]["num_predict"]) + ")", default=argparse.SUPPRESS)
    parser.add_argument("--client-think", help="Set thinking mode for model (default: " + str(defaultOptions.getDefaultConfig()["client"]["think"]) + ")", type=str2bool, default=argparse.SUPPRESS)
    parser.add_argument("--trace-error", help="Add trace info for errors", action='store_true', default=argparse.SUPPRESS)
    parser.add_argument("--test", help="Run tests", action='store_true')
    args = parser.parse_args()
    if "help" in args:
        parser.print_help()
        sys.exit(0)
    if args.test:
        from code_manager.ceditor import unittest as ceditor_unittest
        loader = unittest.TestLoader()
        suite = unittest.TestSuite([
                            loader.loadTestsFromModule(command_parser),
                            loader.loadTestsFromModule(Output),
                            loader.loadTestsFromModule(jsonex),
                            loader.loadTestsFromModule(merge_dict),
                            loader.loadTestsFromModule(ceditor_unittest)
                            ])
        runner = unittest.TextTestRunner(verbosity=2)
        runner.run(suite)
        sys.exit(0)
    objects = Objects()
    objects.output = Output.Output()
    objects.options = options.Options(args.directory, args)
    objects.options.loadConfig()
    objects.handler = Handler(objects)
    objects.engines = Engines(objects)
    chatLoop(objects)

if __name__ == "__main__":
    main()
