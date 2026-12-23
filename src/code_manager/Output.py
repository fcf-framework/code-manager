import unittest
import datetime


class Output:
    def print(self, message, *args):
        print(self.format(message, *args), flush=True)
    def printUserExit(self, firstEmptyLine = True):
        if firstEmptyLine:
            self.print("")
        self.print("User interrupted work")
    def write(self, message, *args):
        print(self.format(message, *args), end="", flush=True)
    def lineLength(self):
        return 61
    def getDecorLine(self, msg="", border=1, center = True, char = "=", lineLen = None):
        if lineLen is None:
            lineLen = self.lineLength()
        if msg == "":
            return msg.center(lineLen, char)
        borderLen    = abs(border)
        if border < 0:
            fillLen      = len(msg) + borderLen*2
            if center:
                msg = msg.center(fillLen, " ")
                msg = msg.center(lineLen, char)
            else:
                msg = msg.ljust(fillLen, " ")
                msg = msg.center(lineLen, char)
        else:
            if center:
                msg = msg.center(lineLen - borderLen*2, " ")
                msg = msg.center(lineLen, char)
            else:
                msg = msg.ljust(lineLen - borderLen*2, " ")
                msg = msg.center(lineLen, char)
        return msg
    def writeDecorLine(self, msg="", border=1, center = True, char="="):
        message = self.getDecorLine(msg, border, center, char)
        print(message, flush=True)
    def firstLineError(self, message, *args):
        print("ERROR: " + self.format(message, *args), flush=True)
    def error(self, message, *args):
        print(self.format(message, *args), flush=True)
    def namedFormat(self, message, **args):
        return self._format(message, args)
    def format(self, message, *args):
        return self._format(message, args)

    def friendlySize(self, size):
        size = int(size)
        size //= 1000000
        if size >= 1000:
            ssize = str(round(size/1000, 1)) +"G"
        else:
            ssize = str(size) +"M"
        return ssize

    def friendlyDate(self, date):
        date = str(date)
        dateVar = datetime.datetime.fromisoformat(date)
        return dateVar.strftime("%d.%m.%Y %H:%M:%S")


    def _format(self, message, args):
        result = ""
        if not message:
            return result
        s = 0
        p = message
        i = 0
        index = 0
        start = 0
        key   = ""
        while index < len(p):
            c = p[index]
            if s == 0:
                if c == '$':
                    key=""
                    start=index
                    s = 1
                else:
                    result += c
            elif s == 1:
                if c == '{':
                    s = 2
                else:
                    s = 0
                    result += '$'
                    result += c
            elif s == 2:
                if c == '{':
                    s = 3
                else:
                    s = 0
                    result += '${'
                    result += c
            elif s == 3:
                if c == '}':
                    s = 4
                else:
                    key += c
            elif s == 4:
                if c == '}':
                    s = 5
                else:
                    s = 3
                    index -= 1
            elif s == 5:
                if c == '$':
                    key = key.strip()
                    try:
                        i       = int(key) - 1
                        result += str(args[i])
                    except Exception as e:
                        try:
                            result += str(args[key])
                        except Exception as e:
                            result += message[start:index+1]
                    i = 0
                    s = 0
                else:
                    s = 3
                    index -= 1
            index += 1
        if s != 0:
            result += message[start:]
        return result
    def formatFix(self, message, *args):
        result = ""
        if not message:
            return result
        s = 0
        p = message
        i = 0
        index = 0
        start = 0
        while index < len(p):
            c = p[index]
            if s == 0:
                if c == '$':
                    start=index #fix
                    s = 1
                else:
                    result += c
            elif s == 1:
                if c == '{':
                    s = 2
                else:
                    s = 0
                    result += '$'
                    result += c
            elif s == 2:
                if c == '{':
                    s = 3
                else:
                    s = 0
                    result += '${'
                    result += c
            elif s == 3:
                if '0' <= c <= '9':
                    i = i * 10 + (ord(c) - ord('0'))
                elif c == '}':
                    s = 4
                elif i == 0 and ord(c) >= ord(' '): # FIX
                    s = 0
                    result += '${{'
                    result += c
            elif s == 4:
                if c == '}':
                    s = 5
                else:
                    s = 3
                    index -= 1
            elif s == 5:
                if c == '$':
                    i -= 1
                    if i < len(args):
                        try:
                            result += str(args[i])
                        except:
                            result += message[start:index+1] #fix
                    else:
                        result += message[start:index+1] #fix
                    i = 0
                    s = 0
                else:
                    s = 3
                    index -= 1
            index += 1
        if s != 0:
            result += message[start:]
        return result

class TestOutputFormat(unittest.TestCase):
    def setUp(self):
        self.output = Output()

    def test_format_basic(self):
        result = self.output.format("Hello ${{1}}$", "World")
        self.assertEqual(result, "Hello World")

    def test_format_multiple_args(self):
        result = self.output.format("${{1}}$ + ${{2}}$ = ${{3}}$", 5, 3, 8)
        self.assertEqual(result, "5 + 3 = 8")

    def test_format_no_args(self):
        result = self.output.format("No placeholders here")
        self.assertEqual(result, "No placeholders here")

    def test_format_dollar_sign(self):
        result = self.output.format("$100", 5)
        self.assertEqual(result, "$100")

    def test_format_double_dollar(self):
        result = self.output.format("${{1}}", "test")
        self.assertEqual(result, "${{1}}")

    def test_format_empty_message(self):
        result = self.output.format("")
        self.assertEqual(result, "")

    def test_format_empty_args(self):
        result = self.output.format("${{1}}$")
        self.assertEqual(result, "${{1}}$")

    def test_format_invalid_index(self):
        result = self.output.format("${{10}}$", "test")
        self.assertEqual(result, "${{10}}$")

    def test_format_negative_index(self):
        result = self.output.format("${{-1}}$", "test")
        self.assertEqual(result, "${{-1}}$")

    def test_format_mixed_content(self):
        result = self.output.format("Price: ${{1}}$$, Name: ${{2}}$", 99.9, "Widget")
        self.assertEqual(result, "Price: 99.9$, Name: Widget")

    def test_format_text_only(self):
        result = self.output.format("Simple text message")
        self.assertEqual(result, "Simple text message")

    def test_format_single_digit(self):
        result = self.output.format("${{1}}$", 5)
        self.assertEqual(result, "5")

    def test_format_string_arg(self):
        result = self.output.format("Greeting: ${{1}}$", "Hello")
        self.assertEqual(result, "Greeting: Hello")

    def test_format_number_with_decimal(self):
        result = self.output.format("${{1}}$", 3.14)
        self.assertEqual(result, "3.14")

    def test_format_consecutive_placeholders(self):
        result = self.output.format("${{1}}$ and ${{2}}$", "A", "B")
        self.assertEqual(result, "A and B")

    def test_format_alternating_text_and_placeholders(self):
        result = self.output.format("Start ${{1}}$ middle ${{2}}$ end", "X", "Y")
        self.assertEqual(result, "Start X middle Y end")

