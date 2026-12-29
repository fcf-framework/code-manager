"""Implementation of the functions toJSON and fromJSON (analogue of src/JSON.js).

The function to_json writes data into a JSON string. If the option "comment" is set, then
comments from the description of the type are added to the result. Strings that contain line
breaks are written as a concatenation of several strings divided by "+". Fields that are not
set in the source value are also written: for them a comment with the default value and an
example of declaring the field is created.

The function from_json parses such a format: comments, concatenation of strings with "+",
trailing commas and the "undefined" value are supported.
"""

import json
import math
import re
from collections.abc import Mapping
from datetime import date, datetime

from .constants import MULTI_TYPE, UNDEFINED_VALUE, is_undefined
from .utils import is_numbered


_NUMBER_RE     = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")
_UNESCAPES     = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "/": "/", "\\": "\\"}
_SPACE_SYMBOLS = " \t\r\n\f\v"


def to_json(a_value, a_options=None, a_type=None):
    """Writes data into a JSON string (analogue of fcf.JSON.toJSON).

    @param mixed a_value    - source value
    @param object a_options - options, the key "comment" enables writing of comments
    @param dict a_type      - description of the type (created by fcf_type)
    @result str             - content of JSON
    """
    if _option(a_options, "comment"):
        result = {"content": ""}
        _to_json(result, a_value, a_type, 2, 0, True)
        return result["content"]
    return json.dumps(_json_value(a_value), ensure_ascii=False, default=str)


def from_json(a_text):
    """Parses a JSON string with comments and concatenation of strings (analogue of fcf.JSON.fromJSON).

    @param mixed a_text - source content of JSON
    @result mixed       - value extracted from the JSON
    """
    if isinstance(a_text, (bytes, bytearray)):
        a_text = a_text.decode("utf-8", "ignore")
    text = str(a_text).lstrip("\ufeff").strip()
    if not text:
        return None
    return _JsonReader(text).parse()


def _option(a_options, a_name):
    if isinstance(a_options, Mapping):
        return a_options.get(a_name)
    return getattr(a_options, a_name, None)


def _pad(a_char, a_length):
    if a_length <= 0:
        return ""
    return a_char * int(a_length)


def _json_value(a_value):
    if isinstance(a_value, Mapping):
        return {str(key): _json_value(item) for key, item in a_value.items()}
    if isinstance(a_value, (list, tuple)):
        return [_json_value(item) for item in a_value]
    if isinstance(a_value, (set, frozenset)):
        return [_json_value(item) for item in sorted(a_value, key=str)]
    if isinstance(a_value, (datetime, date)):
        return a_value.isoformat()
    if isinstance(a_value, float) and math.isnan(a_value):
        return None
    if is_undefined(a_value):
        return None
    return a_value


def _number_to_str(a_value):
    if isinstance(a_value, float):
        if math.isnan(a_value):
            return "null"
        if a_value.is_integer():
            return str(int(a_value))
        return repr(a_value)
    return str(a_value)


def _example_value(a_value):
    if is_undefined(a_value):
        return "undefined"
    return json.dumps(_json_value(a_value), ensure_ascii=False, default=str)


def _type_comment(a_type):
    if not isinstance(a_type, Mapping):
        return None
    holder = a_type.get("comment")
    comment = holder.get("comment") if isinstance(holder, Mapping) else holder
    if a_type.get("type") == MULTI_TYPE:
        for item in a_type.get("types") or []:
            text = _type_comment(item)
            if text:
                return text
    return comment


def _item_from_type(a_type):
    if not isinstance(a_type, Mapping):
        return None
    if a_type.get("type") == MULTI_TYPE:
        for item in a_type.get("types") or []:
            result = _item_from_type(item)
            if result is not None:
                return result
        return None
    return a_type.get("item")


def _object_fields(a_type):
    """Returns the description of the fields of an object type (including "one of many")."""
    if not isinstance(a_type, Mapping):
        return {}
    if a_type.get("type") == MULTI_TYPE:
        for item in a_type.get("types") or []:
            result = _object_fields(item)
            if result:
                return result
        return {}
    fields = a_type.get("fields")
    return fields if isinstance(fields, Mapping) else {}


def _field_from_type(a_type, a_key):
    return _object_fields(a_type).get(a_key)


def _default_value(a_field_type):
    if isinstance(a_field_type, Mapping) and "default" in a_field_type:
        return a_field_type["default"]
    return UNDEFINED_VALUE


def _object_keys(a_value, a_type):
    keys = list(a_value.keys())
    for name in _object_fields(a_type):
        if name not in a_value:
            keys.append(name)
    return keys


def _write_block(a_result, a_lines, a_offset):
    offset = _pad(" ", a_offset)
    a_result["content"] += "\n"
    a_result["content"] += offset + "/**\n"
    incomment = True
    lastOffset = -1
    for line in a_lines:
        if "*/" in line:
            lastOffset = -1
            incomment = False
        if  "/*" in line:
            lastOffset = -1
            incomment = True
        if incomment:
            line = line.replace("*/", "**/")
            if "/*" in line:
                line = line.replace("/*", "/**")
                a_result["content"] += offset + "" + str(line) + "\n"
            else:
                match = re.search(r"\S", line)
                if lastOffset == -1:
                    index = match.start() if match else 0
                    lastOffset = index
                else:
                    index = lastOffset
                innerOffset = " " * index
                line = str(line)
                line = line[:lastOffset].lstrip() + line[lastOffset:]
                a_result["content"] +=  offset + innerOffset+ "* " + line + "\n"
        else:
            a_result["content"] += offset + str(line) + "\n"
    a_result["content"] += offset + "**/\n"


def _write_comment(a_result, a_type, a_current_offset):
    comment = _type_comment(a_type)
    if not comment:
        return False
    _write_block(a_result, str(comment).split("\n"), a_current_offset)
    return True


def _missing_lines(a_key, a_field_type, a_depth):
    """Builds the description of a field that is not set together with all its nested fields."""
    indent  = "  " * a_depth
    nextIndent  = "  " * (a_depth+1)

    lines   = []
    comment = _type_comment(a_field_type)
    if comment:
        lines.extend(str(indent + comment).split("\n"))

    fields  = _object_fields(a_field_type)
    lines.append(indent + "The field \"" + str(a_key) + "\" is not set.")
    if fields:
        lines.append(indent + "Example of declaration: \"" + str(a_key) + "\": { ... }")
        lines.append(indent + "*/")
        lines.append(indent + "\"" + str(a_key) + "\": {")
    else:
        defaultValue = _default_value(a_field_type)
        example = _example_value(_default_value(a_field_type))
        lines.append(indent + "Default value:")
        lines.append(nextIndent + "")

        if isinstance(defaultValue, str):
            buffer = {"content": ""}
            _write_string(buffer, defaultValue, 0)
            exampleArr = buffer["content"].split("\n")
            for i, k in enumerate(exampleArr):
                line = exampleArr[i]
                if i == 0:
                    lines.append(indent + "\"" + str(a_key) + "\": " + line)
                else:
                    lines.append(nextIndent + line)
        else:
            lines.append(indent + "\"" + str(a_key) + "\": " + example)

    for name, sub_type in fields.items():
        lines.append(nextIndent + "/*")
        lines.extend(_missing_lines(name, sub_type, a_depth + 1))
        lines.append(nextIndent + "*/")
        lines.append(nextIndent + "")



    if fields:
        lines.append(indent + "}")
        lines.append(indent + "/*")

    return lines


def _write_missing_comment(a_result, a_key, a_field_type, a_current_offset):
    _write_block(a_result, _missing_lines(a_key, a_field_type, 0), a_current_offset)
    return True


def _write_string(a_result, a_value, a_offset):
    parts  = a_value.split("\n")
    offset = _pad(" ", a_offset)
    result = ""
    for index, part in enumerate(parts):
        if index:
            result += "+\n" + offset
        if index != len(parts)-1:
            part += "\n"
        result += json.dumps(part, ensure_ascii=False)
    a_result["content"] += result


def _write_array(a_result, a_value, a_type, a_single_level_offset, a_current_level_offset):
    item_type = _item_from_type(a_type)
    emp       = True
    a_result["content"] += "["
    for item in a_value:
        if not emp:
            a_result["content"] += ","
        a_result["content"] += "\n"
        a_result["content"] += _pad(" ", a_current_level_offset + a_single_level_offset)
        _to_json(a_result, item, item_type, a_single_level_offset, a_current_level_offset + a_single_level_offset, False)
        emp = False
    if emp:
        a_result["content"] += "]"
    else:
        a_result["content"] += "\n"
        a_result["content"] += _pad(" ", a_current_level_offset)
        a_result["content"] += "]"


def _write_object(a_result, a_value, a_type, a_single_level_offset, a_current_level_offset):
    emp          = True
    last_comment = False
    a_result["content"] += "{"
    for key in _object_keys(a_value, a_type):
        field_type = _field_from_type(a_type, key)
        offset     = a_current_level_offset + a_single_level_offset
        if key not in a_value:
            _write_missing_comment(a_result, key, field_type, offset)
            last_comment = True
            continue
        if not emp:
            a_result["content"] += ","
        a_result["content"] += "\n"
        cur_comment = _write_comment(a_result, field_type, offset)
        if not cur_comment and last_comment:
            a_result["content"] += "\n"
        last_comment = cur_comment
        a_result["content"] += _pad(" ", offset)
        a_result["content"] += json.dumps(str(key), ensure_ascii=False)
        a_result["content"] += ": "
        _to_json(a_result, a_value[key], field_type, a_single_level_offset, offset, False)
        emp = False
    if emp:
        a_result["content"] += "}"
    else:
        a_result["content"] += "\n"
        a_result["content"] += _pad(" ", a_current_level_offset)
        a_result["content"] += "}"


def _to_json(a_result, a_value, a_type, a_single_level_offset, a_current_level_offset, a_top_comment):
    if a_top_comment:
        _write_comment(a_result, a_type, a_current_level_offset)

    if isinstance(a_value, bool):
        a_result["content"] += "true" if a_value else "false"
    elif a_value is None:
        a_result["content"] += "null"
    elif is_undefined(a_value):
        a_result["content"] += "undefined"
    elif isinstance(a_value, (int, float)):
        a_result["content"] += _number_to_str(a_value)
    elif isinstance(a_value, str):
        _write_string(a_result, a_value, a_current_level_offset + a_single_level_offset)
    elif isinstance(a_value, (datetime, date)):
        _write_string(a_result, a_value.isoformat(), a_current_level_offset + a_single_level_offset)
    elif is_numbered(a_value):
        _write_array(a_result, a_value, a_type, a_single_level_offset, a_current_level_offset)
    elif isinstance(a_value, Mapping):
        _write_object(a_result, a_value, a_type, a_single_level_offset, a_current_level_offset)
    else:
        a_result["content"] += json.dumps(_json_value(a_value), ensure_ascii=False, default=str)


class _JsonReader:
    """Parses JSON with comments, concatenation of strings and trailing commas."""

    def __init__(self, a_text):
        self.text   = a_text
        self.index  = 0
        self.length = len(a_text)

    def parse(self):
        value = self._parse_value()
        self._skip_space()
        if self.index < self.length:
            raise ValueError("Unexpected symbol \"" + self.text[self.index] + "\" at position " + str(self.index))
        return value

    def _skip_space(self):
        while self.index < self.length:
            char = self.text[self.index]
            if char in _SPACE_SYMBOLS:
                self.index += 1
            elif self.text.startswith("//", self.index):
                end = self.text.find("\n", self.index)
                self.index = self.length if end < 0 else end + 1
            elif self.text.startswith("/*", self.index):
                end = self.text.find("*/", self.index + 2)
                self.index = self.length if end < 0 else end + 2
            else:
                return

    def _parse_value(self):
        self._skip_space()
        if self.index >= self.length:
            raise ValueError("Unexpected end of data")
        char = self.text[self.index]
        if char == "{":
            return self._parse_object()
        if char == "[":
            return self._parse_array()
        if char in ("\"", "'"):
            return self._parse_string()
        match = _NUMBER_RE.match(self.text, self.index)
        if match:
            text = match.group(0)
            self.index = match.end()
            return float(text) if any(item in text for item in (".", "e", "E")) else int(text)
        word = self._parse_word()
        if word == "true":
            return True
        if word == "false":
            return False
        if word in ("null", "undefined"):
            return None
        raise ValueError("Unexpected value \"" + word + "\" at position " + str(self.index))

    def _parse_word(self):
        start = self.index
        while self.index < self.length and self.text[self.index] not in _SPACE_SYMBOLS + ",}]:+":
            self.index += 1
        if self.index == start:
            raise ValueError("Unexpected symbol \"" + self.text[self.index] + "\" at position " + str(self.index))
        return self.text[start:self.index]

    def _parse_object(self):
        self.index += 1
        result = {}
        while True:
            self._skip_space()
            if self.index >= self.length:
                raise ValueError("Unexpected end of data")
            char = self.text[self.index]
            if char == "}":
                self.index += 1
                return result
            if char == ",":
                self.index += 1
                continue
            key   = self._parse_string()
            self._skip_space()
            if self.index >= self.length or self.text[self.index] != ":":
                raise ValueError("Expected \":\" at position " + str(self.index))
            self.index += 1
            result[key] = self._parse_value()

    def _parse_array(self):
        self.index += 1
        result = []
        while True:
            self._skip_space()
            if self.index >= self.length:
                raise ValueError("Unexpected end of data")
            char = self.text[self.index]
            if char == "]":
                self.index += 1
                return result
            if char == ",":
                self.index += 1
                continue
            result.append(self._parse_value())

    def _parse_string(self):
        parts = []
        while True:
            parts.append(self._read_quoted())
            self._skip_space()
            if self.index < self.length and self.text[self.index] == "+":
                self.index += 1
                self._skip_space()
                continue
            return "".join(parts)

    def _read_quoted(self):
        quote = self.text[self.index]
        self.index += 1
        result = []
        while self.index < self.length:
            char = self.text[self.index]
            if char == "\\":
                result.append(self._read_escape())
                continue
            if char == quote:
                self.index += 1
                return "".join(result)
            result.append(char)
            self.index += 1
        raise ValueError("The string is not closed")

    def _read_escape(self):
        self.index += 1
        if self.index >= self.length:
            raise ValueError("Unexpected end of data")
        char = self.text[self.index]
        self.index += 1
        if char == "u":
            code = self.text[self.index:self.index + 4]
            self.index += 4
            return chr(int(code, 16))
        return _UNESCAPES.get(char, char)
