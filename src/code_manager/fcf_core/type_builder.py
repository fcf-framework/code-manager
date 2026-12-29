"""Implementation of the functions fcf.type and fcf.build (validation and building of data by type).

The description of a type is an ordinary dict. The following keys are used
(the names are kept compatible with the original implementation in fcf.js):

    - "type"                                - nature of the type ("string", "number", "object", ...)
                                              or its numeric code, it is also possible to pass an array
                                              of types (logic "one of many")
    - "require"                             - whether the field is mandatory
    - "convert"                             - whether conversion of the value is allowed
    - "default"                             - default value used if the value does not match the type
    - "comment"                             - comment for the type
    - "min"/"max"                           - boundaries for numbers
    - "length"/"minLength"/"maxLength"      - length parameters for strings
    - "item"                                - description of the type of elements for arrays, numbered
                                              and iterable objects
    - "fields"                              - description of fields for objects
    - "undeclared"                          - rules for fields not described in "fields"
    - "items"                               - list of allowed values for "enum" and "set"

Example:
    from code_manager.fcf_core import fcf_type, fcf_build

    user_type = fcf_type({
        "type": "object",
        "fields": {
            "id":   {"type": "number", "require": True},
            "name": {"type": "string", "maxLength": 32},
            "tags": {"type": "array", "item": "string"},
        },
    })
    user = fcf_build(user_type, {"id": 1, "name": "test", "tags": ["a", "b"]})
"""

import json
import math
from collections.abc import Mapping

from datetime import date, datetime

from .constants import (ANY, ARRAY, BOOLEAN, DATE, ENUM, ITERABLE, MULTI_TYPE, NAN, NULL,
                        NUMBER, NUMBERED, NATURE_NAMES, NATURE_BY_NAME, OBJECT, SET, STRING,
                        UNDEFINED, is_undefined)
from .exceptions import FcfException
from .utils import (create_iterable, is_iterable, is_numbered, normalize_object_address,
                    to_date, to_number, to_str)


def fcf_type(a_type, a_description=None):
    """Creates a description of a type for further validation and building of data.

    @param a_type        - string ("string", "number", ...), numeric code or an array of types
    @param a_description - dict with extended rules of the type description
    @result dict         - type description object containing the internal "_valid" flag
    """
    if isinstance(a_type, dict) and a_type.get("_valid"):
        return a_type
    if not a_type:
        a_type = ANY
    if isinstance(a_type, dict):
        a_description = a_type
        a_type        = a_description.get("type")
    a_description = a_description or {}

    result = {
        "require": a_description.get("require"),
        "convert": a_description.get("convert"),
    }
    if a_description.get("comment"):
        result["comment"] = {"comment": a_description["comment"]}
    if "default" in a_description:
        result["default"] = a_description["default"]

    if isinstance(a_type, str):
        a_type = a_type.replace("|", ";")
        if ";" in a_type:
            a_type = a_type.split(";")

    if isinstance(a_type, (list, tuple)):
        result["type"]  = MULTI_TYPE
        result["types"] = [fcf_type(item) for item in a_type]
        _mark_valid(result)
        return result

    nature = _resolve_nature(a_type)
    if nature is None:
        raise FcfException("UNKNOWN_TYPE", {"type": a_type})

    if nature == ANY:
        result["type"] = ANY
    elif nature == UNDEFINED:
        result["type"] = UNDEFINED
    elif nature == NULL:
        result["type"] = NULL
    elif nature == NAN:
        result["type"] = NAN
    elif nature == BOOLEAN:
        result["type"] = BOOLEAN
    elif nature == NUMBER:
        result["type"] = NUMBER
        result["min"]  = a_description.get("min")
        result["max"]  = a_description.get("max")
    elif nature == STRING:
        result["type"]      = STRING
        result["length"]    = a_description.get("length")
        result["minLength"] = a_description.get("minLength")
        result["maxLength"] = a_description.get("maxLength")
    elif nature == DATE:
        result["type"] = DATE
    elif nature == ARRAY or nature == NUMBERED or nature == ITERABLE:
        result["type"] = nature
        item           = a_description.get("item")
        result["item"] = fcf_type(item) if item else fcf_type(ANY)
    elif nature == OBJECT:
        result["type"]   = OBJECT
        fields           = {}
        description_fld  = a_description.get("fields")
        if isinstance(description_fld, Mapping):
            for key in description_fld:
                fields[key] = fcf_type(description_fld[key])
        result["fields"] = fields
        undeclared       = a_description.get("undeclared")
        if undeclared is True:
            result["undeclared"] = fcf_type(ANY)
        elif undeclared is False:
            result["undeclared"] = False
        elif undeclared is not None:
            result["undeclared"] = fcf_type(undeclared)
        else:
            result["undeclared"] = None
    elif nature == ENUM or nature == SET:
        result["type"]  = nature
        items           = {}
        description_its = a_description.get("items")
        if isinstance(description_its, (list, tuple)):
            for value in description_its:
                key = _item_key(value)
                if key not in items:
                    items[key] = []
                items[key].append(value)
        result["items"] = items
    else:
        raise FcfException("UNKNOWN_TYPE", {"type": a_type})

    _mark_valid(result)
    return result


def fcf_build(a_type, a_value, a_options=None):
    """Performs validation and building of data according to the specified type.

    @param dict a_type    - type description (created by fcf_type) or type description in dict form
    @param mixed a_value  - source value to be validated and built
    @param object a_options - additional options (reserved for future extension)
    @result mixed         - value that has passed validation and conforms to the specified type
    """
    if not (isinstance(a_type, dict) and a_type.get("_valid")):
        a_type = fcf_type(a_type)
    result_info = {"error": False, "path": []}

    a_value = _build_type(a_type, a_value, a_options, result_info, True, False)

    if result_info["error"] == 1:
        raise FcfException("NOT_MATCH_TYPE", {"path": "", "types": result_info.get("types") or []})
    elif result_info["error"] == 2:
        raise FcfException("FIELD_NOT_SET", {"path": ""})

    return a_value


def _mark_valid(a_type):
    a_type["_valid"] = 1
    return a_type


def _resolve_nature(a_type):
    if isinstance(a_type, str):
        return NATURE_BY_NAME.get(a_type)
    if isinstance(a_type, int) and not isinstance(a_type, bool):
        return a_type
    return None


def _is_number(a_value):
    return isinstance(a_value, (int, float)) and not isinstance(a_value, bool) and not math.isnan(a_value)


def _item_key(a_value):
    try:
        hash(a_value)
        return a_value
    except TypeError:
        return json.dumps(a_value, sort_keys=True, default=str)


def _in_items(a_value, a_items):
    key = _item_key(a_value)
    if key in a_items:
        return True
    text = to_str(a_value)
    for item in a_items:
        if to_str(item) == text:
            return True
    return False


def _strict_equal(a_left, a_right):
    if isinstance(a_left, bool) != isinstance(a_right, bool):
        return False
    return a_left == a_right


def _loose_equal(a_left, a_right):
    if a_left is None or a_right is None:
        return a_left is a_right
    if isinstance(a_left, bool) != isinstance(a_right, bool):
        return False
    if isinstance(a_left, str) != isinstance(a_right, str):
        left  = to_number(a_left)
        right = to_number(a_right)
        return not (math.isnan(left) or math.isnan(right)) and left == right
    return a_left == a_right


def _iterate(a_value):
    if isinstance(a_value, Mapping):
        return list(a_value.items())
    if isinstance(a_value, (set, frozenset)):
        return [(item, item) for item in a_value]
    return list(enumerate(a_value))


def _type_to_string(a_type):
    nature = a_type.get("type")
    if nature == ENUM:
        return "enum[" + ";".join(_items_to_json(a_type)) + "]"
    if nature == SET:
        return "set[" + ";".join(_items_to_json(a_type)) + "]"
    return NATURE_NAMES.get(nature, str(nature))


def _items_to_json(a_type):
    result = []
    for values in (a_type.get("items") or {}).values():
        for value in values:
            result.append(json.dumps(value, ensure_ascii=False, default=str))
    return result


def _mark_error(a_result_info, a_value, a_root_type, *a_types):
    a_result_info["error"] = 2 if is_undefined(a_value) else 1
    if a_root_type:
        a_result_info["types"] = list(a_types)


def _build_type(a_type, a_value, a_options, a_result_info, a_root_type, a_force_error):
    nature = a_type.get("type")
    path   = a_result_info["path"]

    if nature == UNDEFINED:
        if is_undefined(a_value):
            a_result_info["error"] = False
        else:
            a_result_info["error"] = 1
            if a_root_type:
                a_result_info["types"] = ["undefined"]

    elif nature == NULL:
        if a_value is None:
            a_result_info["error"] = False
        else:
            _mark_error(a_result_info, a_value, a_root_type, "null")

    elif nature == NAN:
        if isinstance(a_value, float) and math.isnan(a_value):
            a_result_info["error"] = False
        else:
            _mark_error(a_result_info, a_value, a_root_type, "nan")

    elif nature == BOOLEAN:
        value = a_value
        if not isinstance(value, bool) and a_type.get("convert"):
            value = bool(a_value)
        if isinstance(value, bool):
            a_result_info["error"] = False
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "boolean")

    elif nature == NUMBER:
        value = a_value
        if not _is_number(value) and a_type.get("convert"):
            value = to_number(a_value)
        if _is_number(value):
            minimum = a_type.get("min")
            maximum = a_type.get("max")
            if minimum is not None and value < minimum:
                raise FcfException("NUMBER_MIN", {"value": a_value, "min": minimum,
                                                  "path": normalize_object_address(path)})
            elif maximum is not None and value > maximum:
                raise FcfException("NUMBER_MAX", {"value": a_value, "max": maximum,
                                                  "path": normalize_object_address(path)})
            a_result_info["error"] = False
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "number")

    elif nature == STRING:
        value = a_value
        if not isinstance(value, str) and a_type.get("convert"):
            value = to_str(a_value)
        if isinstance(value, str):
            length     = a_type.get("length")
            min_length = a_type.get("minLength")
            max_length = a_type.get("maxLength")
            if length is not None and length != len(value):
                raise FcfException("STRING_LENGTH", {"currentLength": len(value), "length": length,
                                                     "path": normalize_object_address(path)})
            elif min_length is not None and len(value) < min_length:
                raise FcfException("STRING_MIN_LENGTH", {"currentLength": len(value), "minLength": min_length,
                                                         "path": normalize_object_address(path)})
            elif max_length is not None and len(value) > max_length:
                raise FcfException("STRING_MAX_LENGTH", {"currentLength": len(value), "maxLength": max_length,
                                                         "path": normalize_object_address(path)})
            a_result_info["error"] = False
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "string")

    elif nature == DATE:
        value = a_value
        if not isinstance(value, (date, datetime)) and a_type.get("convert"):
            value = to_date(a_value)
        if isinstance(value, (date, datetime)):
            a_result_info["error"] = False
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "date")

    elif nature == MULTI_TYPE:
        a_result_info["error"] = False
        for sub_type in a_type.get("types") or []:
            value = _build_type(sub_type, a_value, a_options, a_result_info, False, False)
            if not a_result_info["error"]:
                a_value = value
                break
        if a_result_info["error"] == 1:
            a_result_info["types"] = [_type_to_string(item) for item in a_type.get("types") or []]

    elif nature == ARRAY or nature == NUMBERED:
        check = isinstance(a_value, (list, tuple)) if nature == ARRAY else is_numbered(a_value)
        if check:
            value = []
            a_result_info["error"] = False
            for index in range(len(a_value)):
                path.append(str(index))
                item = _build_type(a_type.get("item"), a_value[index], a_options, a_result_info, True, False)
                if not a_result_info["error"]:
                    value.append(item)
                else:
                    error_path = normalize_object_address(path)
                    if a_result_info["error"] == 1:
                        raise FcfException("NOT_MATCH_TYPE", {"path": error_path,
                                                              "types": a_result_info.get("types") or []})
                    else:
                        raise FcfException("FIELD_NOT_SET", {"path": error_path})
                path.pop()
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "array" if nature == ARRAY else "numbered")

    elif nature == OBJECT:
        if isinstance(a_value, Mapping):
            value = {}
            a_result_info["error"] = False
            fields = a_type.get("fields") or {}
            for name in fields:
                path.append(name)
                if name not in a_value and "default" not in fields[name]:
                    a_result_info["error"] = 2
                    item = None
                else:
                    item = _build_type(fields[name], a_value.get(name), a_options, a_result_info, True, False)
                if a_result_info["error"] == 2 and not fields[name].get("require"):
                    a_result_info["error"] = False
                    path.pop()
                    continue
                elif not a_result_info["error"]:
                    value[name] = item
                else:
                    error_path = normalize_object_address(path)
                    if a_result_info["error"] == 1:
                        raise FcfException("NOT_MATCH_TYPE", {"path": error_path,
                                                              "types": a_result_info.get("types") or []})
                    else:
                        raise FcfException("FIELD_NOT_SET", {"path": error_path})
                path.pop()

            undeclared = a_type.get("undeclared")
            if undeclared is False:
                for name in a_value:
                    if name not in fields:
                        raise FcfException("UNDECLARED_FIELD", {"path": normalize_object_address(path),
                                                                "field": name})
            elif isinstance(undeclared, dict):
                for name in a_value:
                    if name not in fields:
                        path.append(name)
                        item = _build_type(undeclared, a_value[name], a_options, a_result_info, True, False)
                        if not a_result_info["error"]:
                            value[name] = item
                        else:
                            error_path = normalize_object_address(path)
                            if a_result_info["error"] == 1:
                                raise FcfException("NOT_MATCH_TYPE", {"path": error_path,
                                                                      "types": a_result_info.get("types") or []})
                            else:
                                raise FcfException("FIELD_NOT_SET", {"path": error_path})
                        path.pop()
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "object")

    elif nature == ITERABLE:
        if is_iterable(a_value):
            a_result_info["error"] = False
            value = create_iterable(a_value)
            for key, item in _iterate(a_value):
                path.append(str(key))
                new_item = _build_type(a_type.get("item"), item, a_options, a_result_info, True, True)
                if isinstance(value, list):
                    value.append(new_item)
                elif isinstance(value, set):
                    value.add(new_item)
                else:
                    value[str(key)] = new_item
                if a_result_info["error"]:
                    error_path = normalize_object_address(path)
                    if a_result_info["error"] == 1:
                        raise FcfException("NOT_MATCH_TYPE", {"path": error_path,
                                                              "types": a_result_info.get("types") or []})
                    else:
                        raise FcfException("FIELD_NOT_SET", {"path": error_path})
                path.pop()
            a_value = value
        else:
            _mark_error(a_result_info, a_value, a_root_type, "array")

    elif nature == SET:
        items  = a_type.get("items") or {}
        found  = False
        value  = a_value
        if isinstance(a_value, str):
            emp   = True
            value = []
            for char in a_value:
                if emp:
                    emp = False
                    value.append("")
                if char == "|" or char == ";":
                    emp = True
                else:
                    value[-1] += char
        elif isinstance(value, (list, tuple)):
            value = list(value)
        elif isinstance(value, (set, frozenset)):
            value = list(value)
        if isinstance(value, list):
            valid = True
            for item in value:
                if not _in_items(item, items):
                    valid = False
                    break
            if valid:
                a_result_info["error"] = False
                a_value = value
                found   = True
        if not found:
            _mark_error(a_result_info, a_value, a_root_type, _type_to_string(a_type))

    elif nature == ENUM:
        items = a_type.get("items") or {}
        found = False
        key   = _item_key(a_value) if not is_undefined(a_value) else None
        if key is not None and key in items:
            for value in items[key]:
                eq = _loose_equal(value, a_value) if a_type.get("convert") else _strict_equal(value, a_value)
                if eq:
                    a_result_info["error"] = False
                    a_value = value
                    found   = True
                    break
        if not found:
            _mark_error(a_result_info, a_value, a_root_type, _type_to_string(a_type))

    if a_result_info["error"] and not a_force_error:
        if "default" in a_type:
            a_result_info["error"] = False
            return a_type["default"]
        else:
            return None
    else:
        return a_value


