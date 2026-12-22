from abc import ABC, abstractmethod

class Action(ABC):
    @abstractmethod
    def name(self):
        pass
    @abstractmethod
    def noresponce(self):
        pass
    @abstractmethod
    def quit(self):
        pass
    @abstractmethod
    def sendAction(self, data):
        pass
    @abstractmethod
    def sendActionL1(self, data, history, content):
        pass
    @abstractmethod
    def sendActionL2(self, data, history, content):
        pass
    @abstractmethod
    def printHelp(self):
        pass

