"""Exception of the fcf framework (analogue of fcf.Exception from fcf.js)."""

from collections.abc import Mapping


class FcfException(Exception):
    """Exception with a name and a set of arguments used to build the message."""

    def __init__(self, a_name, a_args=None, a_sub_exception=None):
        super().__init__(a_name)
        self.name       = a_name
        self.args_data  = dict(a_args) if isinstance(a_args, Mapping) else {}
        self.exception  = a_sub_exception
        self.message    = _format_message(a_name, self.args_data)

    def __str__(self):
        return self.message


_EXCEPTION_MESSAGES = {
    "UNKNOWN_TYPE":      "Unknow type {type}",
    "FIELD_NOT_SET":     "The field ({path}) is not set",
    "NOT_MATCH_TYPE":    "The value{path} passed does not match the specified types {types}",
    "UNDECLARED_FIELD":  "Object{path} uses undeclared field \"{field}\"",
    "NUMBER_MIN":        "The value {value}{field_path}less than minimum {min}",
    "NUMBER_MAX":        "The value {value}{field_path}greater than maximum {max}",
    "STRING_LENGTH":     "The string length {currentLength} does not match the specified length {length}{path}",
    "STRING_MIN_LENGTH": "The string length {currentLength} less than minimum {minLength}{path}",
    "STRING_MAX_LENGTH": "The string length {currentLength} greater than maximum {maxLength}{path}",
}


def add_exception(a_name, a_message):
    """Registers a message template for the exception with the given name."""
    _EXCEPTION_MESSAGES[a_name] = a_message


class _MessageValues(dict):
    def __missing__(self, key):
        return ""


def _format_message(a_name, a_args):
    template = _EXCEPTION_MESSAGES.get(a_name)
    if template is None:
        return str(a_args.get("error") or a_name)
    values = _MessageValues(dict(a_args))
    path   = values.get("path")
    types  = values.get("types")
    values["path"]       = " ('" + str(path) + "')" if path else ""
    values["field_path"] = " in the field " + str(path) + " is " if path else ""
    values["types"]      = " (" + ";".join(str(item) for item in types) + ")" if types else ""
    return template.format_map(values)