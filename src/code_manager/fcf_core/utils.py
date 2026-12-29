"""Auxiliary functions of the fcf framework (analogue of the corresponding functions from fcf.js)."""

import json
import math
from collections.abc import Mapping, Sequence
from datetime import date, datetime

from .constants import UNDEFINED_VALUE


def to_str(a_data):
    """Converts data to a string (analogue of fcf.str)."""
    if isinstance(a_data, str):
        return a_data
    if a_data is None or a_data is UNDEFINED_VALUE:
        return ""
    if isinstance(a_data, bool):
        return "true" if a_data else "false"
    if isinstance(a_data, float):
        if math.isnan(a_data):
            return ""
        if a_data.is_integer():
            return str(int(a_data))
        return repr(a_data)
    if isinstance(a_data, (dict, list, tuple, set, frozenset)):
        return json.dumps(_to_json_value(a_data), indent=2, ensure_ascii=False, default=str)
    return str(a_data)


def _to_json_value(a_value):
    if isinstance(a_value, Mapping):
        return {str(key): _to_json_value(item) for key, item in a_value.items()}
    if isinstance(a_value, (list, tuple)):
        return [_to_json_value(item) for item in a_value]
    if isinstance(a_value, (set, frozenset)):
        return [_to_json_value(item) for item in sorted(a_value, key=str)]
    if isinstance(a_value, (datetime, date)):
        return a_value.isoformat()
    if isinstance(a_value, float) and math.isnan(a_value):
        return None
    return a_value


def escape_quotes(a_str, a_quote=None):
    """Escapes quotes with a backslash (analogue of fcf.escapeQuotes)."""
    if isinstance(a_quote, (list, tuple, set)):
        quotes = set(a_quote)
    elif a_quote:
        quotes = {a_quote}
    else:
        quotes = {"\"", "'"}
    result = []
    for char in str(a_str):
        if char == "\\":
            result.append("\\\\")
        elif char in quotes:
            result.append("\\" + char)
        else:
            result.append(char)
    return "".join(result)


def parse_object_address(a_path, a_ex_mode=False):
    """Converts a string with the address of an object into an array with information about its elements."""
    if isinstance(a_path, (list, tuple)):
        result = []
        for part in a_path:
            if isinstance(part, Mapping):
                result.append(dict(part) if a_ex_mode else part.get("part"))
            else:
                result.append({"part": part, "array": False} if a_ex_mode else part)
        return result

    length = len(a_path)
    result = []
    index  = 0
    while index < length:
        while index < length and (a_path[index] <= " " or a_path[index] == "."):
            ++index if False else None
            index += 1
        if index >= length:
            break
        isa = False
        buf = []
        if a_path[index] == "[":
            index += 1
            while index < length and a_path[index] <= " ":
                index += 1
            if index < length and a_path[index] == "[":
                isa = True
                index += 1
                while index < length and a_path[index] <= " ":
                    index += 1
            if index < length and a_path[index] in ("\"", "'"):
                quote = a_path[index]
                index += 1
                sc = 0
                while index < length:
                    char = a_path[index]
                    if char == "\\":
                        if sc % 2:
                            buf.append(char)
                        sc += 1
                    else:
                        buf.append(char)
                        sc = 0
                        if char == quote:
                            break
                    index += 1
                index += 1
                while index < length and a_path[index] != "]":
                    index += 1
                index += 1
                if isa:
                    while index < length and a_path[index] != "]":
                        index += 1
                    index += 1
            else:
                start = index
                while index < length and a_path[index] != "]":
                    index += 1
                buf.extend(a_path[start:index])
                index += 1
                if isa:
                    while index < length and a_path[index] != "]":
                        index += 1
                    index += 1
        else:
            start = index
            while index < length and a_path[index] not in ".[":
                buf.append(a_path[index])
                index += 1
        part = "".join(buf).rstrip()
        result.append({"part": part, "array": isa} if a_ex_mode else part)

    if not result:
        result.append({"part": "", "array": False} if a_ex_mode else "")
    return result


def normalize_object_address(a_path):
    """Normalizes the address of an object (analogue of fcf.normalizeObjectAddress)."""
    arr    = parse_object_address(a_path, True)
    result = ""
    for item in arr:
        key = escape_quotes(item["part"], "\"")
        if item["array"]:
            result += "[[\"" + key + "\"]]"
        else:
            result += "[\"" + key + "\"]"
    return result


def is_iterable(a_value):
    """Checks if the value is iterable (but not a string)."""
    if isinstance(a_value, (str, bytes, bytearray)):
        return False
    return hasattr(type(a_value), "__iter__")


def is_numbered(a_value):
    """Checks if the value is a numbered object (list, tuple, range, ...)."""
    if isinstance(a_value, (str, bytes, bytearray)):
        return False
    return isinstance(a_value, Sequence) and hasattr(a_value, "__len__")


def create_iterable(a_value):
    """Creates an empty container of the same kind as the source one."""
    if isinstance(a_value, (set, frozenset)):
        return set()
    return [] if isinstance(a_value, list) else {}


def to_number(a_value):
    """Converts a value to a number (analogue of JS Number). Returns NaN if the conversion is impossible."""
    if isinstance(a_value, bool):
        return 1.0 if a_value else 0.0
    if isinstance(a_value, (int, float)):
        return float(a_value)
    if isinstance(a_value, (str, bytes, bytearray)):
        text = a_value.decode("utf-8", "ignore").strip() if isinstance(a_value, (bytes, bytearray)) else a_value.strip()
        try:
            return float(int(text))
        except ValueError:
            pass
        try:
            return float(text)
        except ValueError:
            return float("nan")
    return float("nan")


def to_date(a_value):
    """Converts a value to a datetime object. Returns None if the conversion is impossible."""
    if isinstance(a_value, datetime):
        return a_value
    if isinstance(a_value, date):
        return datetime(a_value.year, a_value.month, a_value.day)
    if isinstance(a_value, bool):
        return None
    if isinstance(a_value, (int, float)):
        try:
            return datetime.fromtimestamp(a_value / 1000.0)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(a_value, (str, bytes, bytearray)):
        text = a_value.decode("utf-8", "ignore").strip() if isinstance(a_value, (bytes, bytearray)) else a_value.strip()
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            pass
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
    return None