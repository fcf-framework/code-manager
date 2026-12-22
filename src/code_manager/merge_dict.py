import copy
import unittest

def mergeDicts(base, update, merge_paths=None, path=""):
    if merge_paths is None:
        merge_paths = []

    if path == "":
        result = copy.deepcopy(base)
        source = copy.deepcopy(update)
    else:
        result = base
        source = update

    def search(string, substring):
        try:
            return string.index(substring) == 0
        except Exception:
            return False

    def concatPath(path, item):
        if path == "":
            return item
        else:
            return path + "." + item

    for key, value in source.items():
        if key in result:
            isR = isinstance(result[key], dict)
            isS = isinstance(value, dict)
            if isR != isS:
                continue
            if not isR:
                result[key] = value
                continue
        else:
            result[key] = value
            continue

        itemPath = concatPath(path, key)
        deepMode=False
        for mergePath in merge_paths:
            if search(mergePath, itemPath):
                deepMode = True
                break
        if deepMode:
            if key in result:
                mergeDicts(result[key], value, merge_paths, itemPath)
            else:
                result[key] = value
        else:
            result[key] = value

    return result


class TestMergeDicts(unittest.TestCase):
    def test_simple_merge(self):
        base = {'a': 1, 'b': 2}
        update = {'b': 3, 'c': 4}
        result = mergeDicts(base, update)
        self.assertEqual(result, {'a': 1, 'b': 3, 'c': 4})

    def test_merge_with_paths1(self):
        base = {'a': {'b': 1, 'c': 2}}
        update = {'a': {'b': 3, 'd': 4}}
        result = mergeDicts(base, update, ['a'])
        self.assertEqual(result, {'a': {'b': 3, 'c': 2, 'd': 4}})

    def test_merge_with_paths1(self):
        base = {'a': {'b': 1, 'c': 2}}
        update = {'a': {'b': 3, 'd': 4}}
        result = mergeDicts(base, update, ['a.b'])
        self.assertEqual(result, {'a': {'b': 3, 'c': 2, 'd': 4}})


    def test_merge_multiple_paths(self):
        base = {'a': {'b': 1}, 'c': {'d': 2}}
        update = {'a': {'b': 3}, 'c': {'d': 4}}
        result = mergeDicts(base, update, ['a.b', 'c.d'])
        self.assertEqual(result, {'a': {'b': 3}, 'c': {'d': 4}})

    def test_merge_with_missing_path(self):
        base = {'a': {'b': 1}}
        update = {'a': {'c': 2}}
        result = mergeDicts(base, update, ['a.b'])
        self.assertEqual(result, {'a': {'b': 1, 'c': 2}})

    def test_merge_with_missing_key_in_update(self):
        base = {'a': {'b': 1}}
        update = {'a': {}}
        result = mergeDicts(base, update, ['a.b'])
        self.assertEqual(result, {'a': {'b': 1}})

    def test_merge_with_non_dict_value(self):
        base = {'a': {'b': 1}}
        update = {'a': {'b': 'new'}}
        result = mergeDicts(base, update, ['a.b'])
        self.assertEqual(result, {'a': {'b': 'new'}})

    def test_merge_with_multiple_levels(self):
        base = {'a': {'b': {'c': 1}}}
        update = {'a': {'b': {'c': 2, 'd': 3}}}
        result = mergeDicts(base, update, ['a.b.c'])
        self.assertEqual(result, {'a': {'b': {'c': 2, 'd': 3}}})

    def test_merge_with_nonexistent_path(self):
        base = {'a': {'b': 1}}
        update = {'x': {'y': 2}}
        result = mergeDicts(base, update, ['x.y'])
        self.assertEqual(result, {'a': {'b': 1}, 'x': {'y': 2}})

    def test_merge_with_empty_merge_paths(self):
        base = {'a': 1}
        update = {'b': 2}
        result = mergeDicts(base, update, [])
        self.assertEqual(result, {'a': 1, 'b': 2})

    def test_merge_with_non_dict_base(self):
        base = {'a': 1}
        update = {'a': 2}
        result = mergeDicts(base, update, ['a'])
        self.assertEqual(result, {'a': 2})

    def test_merge_with_non_dict_update(self):
        base = {'a': {'b': 1}}
        update = {'a': 2}
        result = mergeDicts(base, update, ['a.b'])
        self.assertEqual(result, {'a': {'b': 1}})

    def test_merge_with_multiple_paths_and_missing_keys(self):
        base = {'a': {'b': 1}, 'c': {'d': 2}}
        update = {'a': {'e': 3}, 'c': {'f': 4}}
        result = mergeDicts(base, update, ['a.b', 'c.d'])
        self.assertEqual(result, {'a': {'b': 1, 'e': 3}, 'c': {'d': 2, 'f': 4}})

    def test_merge_with_overlapping_paths(self):
        base = {'a': {'b': 1, 'c': 2}}
        update = {'a': {'b': 3, 'c': 4}}
        result = mergeDicts(base, update, ['a.b', 'a.c'])
        self.assertEqual(result, {'a': {'b': 3, 'c': 4}})

    def test_merge_with_non_string_paths(self):
        base = {'a': {'b': 1}}
        update = {'a': {'b': 2}}
        result = mergeDicts(base, update, [['a', 'b']])
        self.assertEqual(result, {'a': {'b': 2}})

    def test_merge_with_mixed_paths(self):
        base = {'a': {'b': 1}, 'c': {'d': 2}}
        update = {'a': {'b': 3}, 'c': {'d': 4}}
        result = mergeDicts(base, update, ['a.b', 'c.d'])
        self.assertEqual(result, {'a': {'b': 3}, 'c': {'d': 4}})

    def test_merge_with_nonexistent_key_in_base(self):
        base = {'a': {'b': 1}}
        update = {'c': {'d': 2}}
        result = mergeDicts(base, update, ['c.d'])
        self.assertEqual(result, {'a': {'b': 1}, 'c': {'d': 2}})

    def test_merge_with_multiple_paths_and_partial_match(self):
        base = {'a': {'b': 1, 'c': 2}}
        update = {'a': {'b': 3}, 'd': {'e': 4}}
        result = mergeDicts(base, update, ['a.b', 'd.e'])
        self.assertEqual(result, {'a': {'b': 3, 'c': 2}, 'd': {'e': 4}})

    def test_merge_with_empty_update(self):
        base = {'a': 1}
        update = {}
        result = mergeDicts(base, update)
        self.assertEqual(result, {'a': 1})

    def test_merge_with_empty_base(self):
        base = {}
        update = {'a': 1}
        result = mergeDicts(base, update)
        self.assertEqual(result, {'a': 1})

