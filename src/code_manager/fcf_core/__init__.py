"""Python port of the fcf.type and fcf.build functions from the fcf-framework-core package."""

from .constants import (ANY, ARRAY, BOOLEAN, DATE, ENUM, ITERABLE, MULTI_TYPE, NAN, NULL,
                        NUMBER, NUMBERED, OBJECT, SET, STRING, UNDEFINED, UNDEFINED_VALUE,
                        is_undefined)
from .exceptions import FcfException, add_exception
from .to_json import from_json, to_json
from .type_builder import fcf_build, fcf_type
from .utils import (create_iterable, escape_quotes, is_iterable, is_numbered,
                    normalize_object_address, parse_object_address, to_date, to_number, to_str)

__all__ = [
    "fcf_type",
    "fcf_build",
    "FcfException",
    "add_exception",
    "to_json",
    "from_json",
    "UNDEFINED", "NULL", "NAN", "BOOLEAN", "NUMBER", "STRING", "DATE",
    "OBJECT", "ARRAY", "ITERABLE", "NUMBERED", "ENUM", "SET", "ANY", "MULTI_TYPE",
    "UNDEFINED_VALUE", "is_undefined",
    "to_str", "to_number", "to_date", "escape_quotes",
    "parse_object_address", "normalize_object_address",
    "is_iterable", "is_numbered", "create_iterable",
]