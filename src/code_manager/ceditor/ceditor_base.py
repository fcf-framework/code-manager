import copy

class CEditorBase:
    class Key:
        def __init__(self, key="", ckeys = []):
            self.key = key
            self.ckeys = copy.deepcopy(ckeys)
        def isEmpty(self):
            return len(self.key) == 0 and len(self.ckeys) == 0
        def isKeys(self, keys):
            if len(keys) == 0:
                return True
            for key in keys:
                if len(key) == 0:
                    continue
                elif len(key) == 1 and key == self.key:
                    continue
                elif key in self.ckeys:
                    continue
                return False
            return True

    class Position:
        def __init__(self, row = 0, col = 0):
            self.col = col
            self.row = row

        def clear(self):
            self.row = 0
            self.col = 0

        def clone(self):
            return CEditorBase.Position(self.row, self.col)

        def empty(self):
            return self.row == 0 and self.col == 0

        def less(self, position):
            return self.row < position.row or (self.row == position.row and self.col < position.col)

        def equal(self, position):
            return self.row == position.row and self.col == position.col


