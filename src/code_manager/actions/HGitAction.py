
import re
import os
import subprocess
from .Action import Action
from .. import file_operations

class GitAgent():
    def __init__(self, objects):
        self._objects = objects
    def isRepository(self, options):
        dir = file_operations.resolvePath(options, ".git")
        return os.path.exists(dir) and ( os.path.isdir(dir) or os.path.isfile(dir) )
    def getFileDiff(self, file, cachedOnly):
        result = ""
        if cachedOnly:
            command = ["git", "diff", "--cached", file]
        else:
            command = ["git", "diff", "HEAD", file]
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            result += procResult.stdout
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Command (${{1}}$) failed: ${{2}}$", scommand, e) )
        return result
    def getStagedContent(self, file):
        result = ""
        command = ["git", "show", f":{file}"]
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            result += procResult.stdout
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Command (${{1}}$) failed: ${{2}}$", scommand, e) )
        return result
    def getChanges(self, options, cachedOnly):
        result = []
        regGitStatusCommand=re.compile(r"\s*(\S+)\s*(.*)")

        cachedFiles = []
        command = ["git", "diff", "--name-only", "--cached"]
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            for line in procResult.stdout.splitlines():
                if len(line):
                    cachedFiles.append(line)
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Command (${{1}}$) failed: ${{2}}$", scommand, e) )

        command = ["git", "status", "-uall", "--short"]
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            counter = 1
            for line in procResult.stdout.splitlines():
                m = regGitStatusCommand.match(line)
                if not m:
                    continue
                mode = m.group(1)
                file = m.group(2)
                if os.path.isdir(file):
                    continue
                if cachedOnly and file not in cachedFiles:
                    continue
                result.append({ "mode": mode, "file": file})
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Command (${{1}}$) failed: ${{2}}$", scommand, e) )
        return result
    def getLastFileState(self, file, options):
        command    = ["git", "show", f"HEAD:{file}"]
        execResult = subprocess.run(command, capture_output=True, text=True, check=True)
        return execResult.stdout

class HGAgent():
    def __init__(self, objects):
        self._objects = objects
    def isRepository(self, options):
        dir = file_operations.resolvePath(options, ".hg")
        return os.path.exists(dir)
    def getFileDiff(self, file, cachedOnly):
        result = ""
        command = ["hg", "diff", file]
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            result += procResult.stdout
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Command (${{1}}$) failed: ${{2}}$", scommand, e) )
        return result
    def getChanges(self, options, cachedOnly):
        command = ["hg", "status"]
        if cachedOnly:
            command.append("-a")
            command.append("-m")
            command.append("-d")
        result = []
        regGitStatusCommand=re.compile(r"\s*(\S+)\s*(.*)")
        try:
            procResult = subprocess.run(command, capture_output=True, text=True)
            counter = 1
            for line in procResult.stdout.splitlines():
                m = regGitStatusCommand.match(line)
                if not m:
                    continue
                mode = m.group(1)
                file = m.group(2)
                if os.path.isdir(file):
                    continue
                if len(mode) and mode[0] == "!":
                    mode = "D";
                result.append({ "mode": mode, "file": file})
        except Exception as e:
            scommand = " ".join(command)
            raise Exception( self._objects.output.format("Command (${{1}}$) failed: ${{2}}$", scommand, e) )
        return result
    def getLastFileState(self, file, options):
        command    = ["hg", "cat", f"{file}"]
        execResult = subprocess.run(command, capture_output=True, text=True, check=True)
        return execResult.stdout

class HGitAction(Action):
    def __init__(self, objects):
        self._objects = objects
        self._options    = self._objects.handler.options
        self._noresponce = False
        self._gitAgent   = GitAgent(self._objects)
        self._hgAgent    = HGAgent(self._objects)
    def name(self):
        return "vcs"
    def quit(self):
        return False
    def noresponce(self):
        return False
    def printHelp(self):
        self._objects.output.print("  [[vcs      - Builds a request based on changes from the version control system (Git/Mercurial)")
        self._objects.output.print("               Example: [[vcs --hg --commit-name/]] ")
        self._objects.output.print("               <--git|--hg>    Specifies which version control system to work with, detected automatically by default")
        self._objects.output.print("               <--commit-name> The model invents a commit name based on the current changes ")
        self._objects.output.print("               <--cached>      Analyze only staged files")
        self._objects.output.print("               <--nosend>      Prints the result to the terminal, but does not send it to the model")
        self._objects.output.print("               /]]")
    def sendAction(self, data):
        self._noresponce = False
        cashedOnly = "--cached" in data["params"]
        vcs              = self._getVCSAgent(data)
        vcsChangesResult = vcs.getChanges(self._options, cashedOnly)
        if len(vcsChangesResult) == 0:
            self._objects.output.print("")
            self._objects.output.print("There are no changes in the repository")
            self._noresponce = True
            data["content"] = "There are no changes in the repository"
            data["notag"] = True
            return False
        content = self._getVCSChangesForModel(vcs, vcsChangesResult, cashedOnly)
        if "--commit-name" in data["params"]:
            content = self._getCommentNameContentForModel(content)
        data["content"] = content
        data["notag"] = True
    def sendActionL1(self, data, history, content):
        pass
    def sendActionL2(self, data, history, content):
        pass
    def _getVCSAgent(self, data):
        hg=True
        git=True
        if "--hg" in data["params"] or "--git" in data["params"]:
            hg = "--hg" in data["params"]
            git = "--git" in data["params"]
        if git and self._gitAgent.isRepository(self._options):
            return self._gitAgent;
        if hg and self._hgAgent.isRepository(self._options):
            return self._hgAgent;
        raise Exception(self._objects.output.format("The directory is not a repository"))
    def _getVCSChanges(self, vcs, data):
        pass
    def _getVCSChangesForModel(self, vcs, files, cachedOnly=False):
        content = ""
        for info in files:
            fileName = info['file']
            if info["mode"][0] == "M":
                vcsContent = vcs.getLastFileState(fileName, self._objects.handler.options)
                newContent = vcs.getFileDiff(fileName, cachedOnly)
                content += self._objects.output.namedFormat(
                                "\n--- Modified file '${{fileName}}$' ---\n"+
                                "\n"+
                                "Old content of the file '${{fileName}}$':\n"+
                                "[[file ${{fileName}}$]]\n"+
                                "${{vcsContent}}$\n"+
                                "[[/file]]\n"+
                                "\n"+
                                "New content of the file '${{fileName}}$' (Diff):\n"+
                                "[[file ${{fileName}}$.diff]]\n"+
                                "${{newContent}}$\n"+
                                "[[/file]]\n"
                                ,
                                fileName   = fileName,
                                vcsContent = vcsContent,
                                newContent = newContent,
                                )
            elif info["mode"][0] in ["?", "A"]:
                if cachedOnly and hasattr(vcs, "getStagedContent"):
                    currentFileContent = vcs.getStagedContent(fileName)
                else:
                    currentFileContent = file_operations.readFile(self._objects.output, self._options, fileName)
                content += self._objects.output.namedFormat(
                                "\n--- A new file has been created '${{fileName}}$' ---\n"+
                                "\n"+
                                "New content of the file '${{fileName}}$':\n"+
                                "[[file ${{fileName}}$]]\n"+
                                "${{newContent}}$\n"+
                                "[[/file]]\n"
                                ,
                                fileName   = fileName,
                                newContent = currentFileContent
                                )
            elif info["mode"][0] == "D":
                content += self._objects.output.namedFormat(
                                "\n--- The file '${{fileName}}$' has been deleted ---\n"+
                                "\n"
                               ,
                               fileName   = fileName
                               )
        return content
    def _getCommentNameContentForModel(self, changesContent):
        return self._objects.output.namedFormat(
                "Can you generate a commit name based on the changes. Answer briefly. You must generate a commit name:\n"+
                "${{changes}}$\n"+
                "Invent a git commit name in the format.[[clipboard]] COMMIT_NAME [[/clipboard]]. "+
                "The name should look like a regular sentence. I.e. wrap the answer in the Markdown block [[clipboard]]. "+
                "Take into account that both the old version and the new one may be provided, files may be deleted and new ones created. "+
                "Look at the files provided above. The name should contain a short description of the changed logical block"
                ,
                changes = changesContent)

