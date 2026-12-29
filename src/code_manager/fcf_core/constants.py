"""Nature types of values (analogue of fcf.UNDEFINED ... fcf.ANY from fcf.js)."""


UNDEFINED = 0
NULL      = 1
NAN       = 2
BOOLEAN   = 3
NUMBER    = 4
STRING    = 5
DATE      = 6
OBJECT    = 7
ARRAY     = 8
ITERABLE  = 9
NUMBERED  = 10
ENUM      = 11
SET       = 12
ANY       = -1

# Internal code of the type "one of many" (analogue of fcf.type for an array of types)
MULTI_TYPE = -100


NATURE_NAMES = {
    UNDEFINED: "undefined",
    NULL:      "null",
    NAN:       "nan",
    BOOLEAN:   "boolean",
    NUMBER:    "number",
    STRING:    "string",
    DATE:      "date",
    OBJECT:    "object",
    ARRAY:     "array",
    ITERABLE:  "iterable",
    NUMBERED:  "numbered",
    ENUM:      "enum",
    SET:       "set",
    ANY:       "any",
}


NATURE_BY_NAME = {
    "any":       ANY,
    "undefined": UNDEFINED,
    "null":      NULL,
    "nan":       NAN,
    "boolean":   BOOLEAN,
    "number":    NUMBER,
    "string":    STRING,
    "date":      DATE,
    "object":    OBJECT,
    "array":     ARRAY,
    "iterable":  ITERABLE,
    "numbered":  NUMBERED,
    "enum":      ENUM,
    "set":       SET,
}


class UndefinedType:
    """Type of the value that is not set (analogue of JS undefined)."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self):
        return "undefined"

    def __bool__(self):
        return False


UNDEFINED_VALUE = UndefinedType()


def is_undefined(a_value):
    """Returns True for the UNDEFINED_VALUE sentinel and for None (Python analogue of undefined)."""
    return a_value is UNDEFINED_VALUE or a_value is None