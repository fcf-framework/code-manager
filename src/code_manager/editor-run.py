import sys
from code_manager import ceditor
import datetime

def append_text_to_file(file_path, text_to_append):
    now = datetime.datetime.now()
    try:
        with open(file_path, 'a') as file:
            file.write(str(now) + ": " + text_to_append + '\n')
    except Exception as e:
        print(f"Error: {e}", flush=True)
def log(text):
    append_text_to_file("log.txt", text)


def onKey(editor, key):
    if key.isKeys(["`"]):
        editor.stop()
    if key.isKeys(["[", "Alt"]):
        editor.content("123 123 123")
        return False
    if key.isKeys(["o", "Alt"]):
        options = editor.options()
        options.prefix = "Test: "
        editor.options(options)
        return False
    if key.isKeys(["]", "Alt"]):
        options = editor.options()
        options.prefix = "pref1\npref2\npref3\nTest: "
        editor.options(options)
        return False




print("")
ed = ceditor.CEditor()
options = ed.options()
options.onKey = onKey
options.width = 0
options.prefix = "Press Alt+[ to print the new text\n\Press Alt+]/Alt+o to print a new prefix\nPress \"`\" to exit: "
ed.options(options)
res = ed.read()

log(f"{res}")
print("")




