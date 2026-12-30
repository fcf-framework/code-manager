import json as _json
import re as _re
import unittest
from .Output import Output
from .fcf_core import fcf_type, fcf_build, to_json, from_json


class JsonParser:

    def __init__(self, output):
        self._comments = []
        self._current_line = 0
        self._output = output

    def parse(self, text: str, comments: bool = True):
        return from_json(text)
        if comments:
            text = self._removeComments(text)
        try:
            return _json.loads(text)
        except _json.JSONDecodeError as e:
            raise ValueError( self._output.format( "Ошибка парсинга JSON: ${{1}}$", e) )

    def parseFile(self, filepath: str):
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        return self.parse(content)

    def validate(self, text: str) -> bool:
        try:
            cleaned_text = self._removeComments(text)
            _json.loads(cleaned_text)
            return True
        except _json.JSONDecodeError:
            return False

    def getParsedValue(self, text: str, path: str = '') -> any:
        cleaned_text = self._removeComments(text)
        data = _json.loads(cleaned_text)

        if not path:
            return data

        keys = path.split('.')
        current = data

        for key in keys:
            if isinstance(current, dict):
                current = current.get(key)
            elif isinstance(current, list):
                try:
                    current = current[int(key)]
                except (ValueError, IndexError):
                    return None
            else:
                return None

        return current

    def _removeComments(self, text: str) -> str:
        result = []
        i = 0
        in_string = False
        escape_next = False

        while i < len(text):
            char = text[i]

            if escape_next:
                result.append(char)
                escape_next = False
            elif char == '\\' and in_string:
                result.append(char)
                escape_next = True
            elif char == '"' and not escape_next:
                in_string = not in_string
                result.append(char)
            elif not in_string:
                if char == '/' and i + 1 < len(text):
                    next_char = text[i + 1]

                    if next_char == '/':
                        while i < len(text) and text[i] != '\n':
                            i += 1
                        continue

                    elif next_char == '*':
                        i += 1
                        comment_start = i

                        while i < len(text):
                            if text[i:i+2] == '*/':
                                i += 2
                                break
                            i += 1
                        continue

                result.append(char)
            else:
                result.append(char)

            i += 1

        return ''.join(result)



class TestJsonParser(unittest.TestCase):
    def setUp(self):
        self.output = Output()
        self.parser = JsonParser(self.output)

    def test_parse_basic_object(self):
        text = '{"name": "test", "value": 123}'
        result = self.parser.parse(text)
        self.assertEqual(result['name'], 'test')
        self.assertEqual(result['value'], 123)

    def test_parse_basic_array(self):
        text = '[1, 2, 3]'
        result = self.parser.parse(text)
        self.assertEqual(result, [1, 2, 3])

    def test_parse_with_single_line_comment(self):
        text = '{"name": "test"} // this is a comment'
        result = self.parser.parse(text)
        self.assertEqual(result['name'], 'test')

    def test_parse_with_multi_line_comment(self):
        text = '''{"name": "test"} /* this is 
a multi-line comment */'''
        result = self.parser.parse(text)
        self.assertEqual(result['name'], 'test')

    def test_parse_invalid_json(self):
        text = '{invalid json}'
        with self.assertRaises(ValueError):
            self.parser.parse(text)

    def test_validate_valid_json(self):
        text = '{"key": "value"}'
        result = self.parser.validate(text)
        self.assertTrue(result)

    def test_validate_invalid_json(self):
        text = '{invalid}'
        result = self.parser.validate(text)
        self.assertFalse(result)

    def test_parse_file(self):
        import tempfile
        import os
        cacheDir = os.path.join(os.getcwd(), "test_cache")
        os.makedirs(cacheDir, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, dir=cacheDir) as f:
            f.write('{"test": "data"}')
            filepath = f.name
        try:
            result = self.parser.parseFile(filepath)
            self.assertEqual(result['test'], 'data')
        finally:
            os.unlink(filepath)

    def test_get_parsed_value_root(self):
        text = '{"name": "John", "age": 30}'
        result = self.parser.getParsedValue(text, '')
        self.assertIsInstance(result, dict)

    def test_get_parsed_value_nested_object(self):
        text = '{"user": {"name": "John"}}'
        result = self.parser.getParsedValue(text, 'user.name')
        self.assertEqual(result, 'John')

    def test_get_parsed_value_array_index(self):
        text = '[1, 2, 3]'
        result = self.parser.getParsedValue(text, '0')
        self.assertEqual(result, 1)

    def test_get_parsed_value_nested_array(self):
        text = '{"items": [[1, 2], [3, 4]]}'
        result = self.parser.getParsedValue(text, 'items.1.0')
        self.assertEqual(result, 3)

    def test_get_parsed_value_nonexistent_key(self):
        text = '{"name": "test"}'
        result = self.parser.getParsedValue(text, 'nonexistent')
        self.assertIsNone(result)

    def test_get_parsed_value_invalid_index(self):
        text = '[1, 2, 3]'
        result = self.parser.getParsedValue(text, '5')
        self.assertIsNone(result)

    def test_parse_empty_object(self):
        text = '{}'
        result = self.parser.parse(text)
        self.assertEqual(result, {})

    def test_parse_empty_array(self):
        text = '[]'
        result = self.parser.parse(text)
        self.assertEqual(result, [])

    def test_parse_unicode_characters(self):
        text = '{"message": "Привет мир"}'
        result = self.parser.parse(text)
        self.assertEqual(result['message'], 'Привет мир')

    def test_parse_special_characters_in_string(self):
        text = '{"text": "Hello \\nWorld"}'
        result = self.parser.parse(text)
        self.assertEqual(result['text'], 'Hello \nWorld')

    def test_parse_null_value(self):
        text = '{"value": null}'
        result = self.parser.parse(text)
        self.assertIsNone(result['value'])

    def test_parse_boolean_values(self):
        text = '{"active": true, "disabled": false}'
        result = self.parser.parse(text)
        self.assertTrue(result['active'])
        self.assertFalse(result['disabled'])
