import codecs
import ctypes
import locale
import os
import re
import subprocess
import tempfile
import threading

createNoWindow = 0x08000000

_streamChunk = 1024
_streamJoinTimeout = 5.0

_isWindows = hasattr(ctypes, 'windll')


def _kernelFunction(name):
    if not _isWindows:
        return None
    try:
        func = getattr(ctypes.windll.kernel32, name, None)
    except (OSError, AttributeError):
        return None
    if func is None:
        return None
    func.restype = ctypes.c_uint
    func.argtypes = []
    return func


_getConsoleOutputCp = _kernelFunction('GetConsoleOutputCP')
_getAcp = _kernelFunction('GetACP')
_getOemCp = _kernelFunction('GetOEMCP')

_ansiRe = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)')
_cyrillicRe = re.compile(r'[\u0400-\u04FF]')
_boxChars = set('░▒▓│┤╡╢╖╕╣║╗╝╜╛┐└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀')

_codePages = {
    20127: 'ascii',
    65001: 'utf-8',
    1200: 'utf-16-le',
    1201: 'utf-16-be',
    12000: 'utf-32-le',
    12001: 'utf-32-be',
    850: 'cp850',
    866: 'cp866',
    874: 'cp874',
    932: 'cp932',
    936: 'cp936',
    949: 'cp949',
    950: 'cp950',
    1250: 'cp1250',
    1251: 'cp1251',
    1252: 'cp1252',
    1253: 'cp1253',
    1254: 'cp1254',
    1255: 'cp1255',
    1256: 'cp1256',
    1257: 'cp1257',
    1258: 'cp1258',
}

_systemEncoding = None


def _codePage(func, default=0):
    if func is None:
        return default
    try:
        value = func()
    except OSError:
        return default
    return value or default


def consoleCodePage():
    if not _isWindows:
        return 65001
    return _codePage(_getConsoleOutputCp)


def ansiCodePage():
    if not _isWindows:
        return 65001
    return _codePage(_getAcp)


def oemCodePage():
    if not _isWindows:
        return 65001
    return _codePage(_getOemCp)


def activeCodePage():
    try:
        proc = subprocess.Popen(['chcp'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        raw = proc.communicate()[0]
        match = re.search(rb'(\d+)', raw)
        if match:
            return int(match.group(1))
    except OSError:
        pass
    return consoleCodePage() or oemCodePage()


def _codepageName(codePage):
    if not codePage:
        return None
    name = _codePages.get(codePage, 'cp%d' % codePage)
    try:
        codecs.lookup(name)
    except (LookupError, ValueError):
        return None
    return name


def systemCodePages():
    pages = []
    for cp in (oemCodePage(), ansiCodePage(), activeCodePage()):
        if cp and cp not in pages:
            pages.append(cp)
    return pages


def systemEncoding():
    global _systemEncoding
    if _systemEncoding is None:
        for cp in systemCodePages():
            name = _codepageName(cp)
            if name:
                _systemEncoding = name
                break
        else:
            try:
                _systemEncoding = locale.getpreferredencoding(False) or 'utf-8'
            except Exception:
                _systemEncoding = 'utf-8'
    return _systemEncoding


def encodingCandidates():
    names = []
    for cp in systemCodePages():
        name = _codepageName(cp)
        if name and name not in names:
            names.append(name)
    try:
        preferred = locale.getpreferredencoding(False)
        if preferred:
            codecs.lookup(preferred)
            if preferred not in names:
                names.append(preferred)
    except (LookupError, ValueError):
        pass
    for name in ('cp866', 'cp1251'):
        if name not in names:
            names.append(name)
    return names


def _looksLikeUtf16(data):
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return True
    if len(data) < 4:
        return False
    zeros = data.count(b'\x00')
    if zeros <= len(data) // 4:
        return False
    return data[1::2].count(0) > data[0::2].count(0)


def _score(text):
    if not text:
        return -1.0
    cyrillic = len(_cyrillicRe.findall(text))
    box = sum(1 for ch in text if ch in _boxChars)
    bad = text.count('\ufffd')
    return (cyrillic * 2.0 - box * 3.0 - bad * 5.0) / len(text)


def detectEncoding(data):
    if not data:
        return 'utf-8'
    if _looksLikeUtf16(data):
        return 'utf-16'
    try:
        data.decode('utf-8')
        return 'utf-8'
    except UnicodeDecodeError:
        pass

    candidates = encodingCandidates()
    bestName, bestScore = candidates[0], float('-inf')
    for name in candidates:
        score = _score(data.decode(name, errors='replace'))
        if score > bestScore:
            bestName, bestScore = name, score
    return bestName


def decodeOutput(data, encoding=None, errors='replace'):
    if not data:
        return ''
    return data.decode(encoding or detectEncoding(data), errors=errors)


def stripAnsi(text):
    return _ansiRe.sub('', text)


class Result:
    def __init__(self, command, returncode, stdout='', stderr='', encoding='utf-8', timedOut=False):
        self.command = command
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.encoding = encoding
        self.timedOut = timedOut

    @property
    def ok(self):
        return self.returncode == 0 and not self.timedOut

    @property
    def output(self):
        if self.stdout and self.stderr:
            return self.stdout + '\n' + self.stderr
        return self.stdout or self.stderr


def _toCommandLine(command):
    if isinstance(command, (list, tuple)):
        return subprocess.list2cmdline([str(part) for part in command])
    return str(command)


def writeBat(commands, directory=None):
    if isinstance(commands, str):
        lines = commands.splitlines()
    else:
        lines = [_toCommandLine(item) for item in commands]
    body = '\r\n'.join(['@echo off'] + lines) + '\r\n'
    handle, path = tempfile.mkstemp(suffix='.bat', prefix='winrun_', dir=directory)
    with os.fdopen(handle, 'w', encoding='mbcs', errors='replace', newline='') as fh:
        fh.write(body)
    return path


def _popen(command, cwd=None, env=None, hideWindow=True, mergeStderr=False, stdin=subprocess.DEVNULL):
    line = _toCommandLine(command)
    creationflags = createNoWindow if (hideWindow and _isWindows) else 0
    return subprocess.Popen(
        ['cmd.exe', '/d', '/c', line],
        cwd=cwd,
        env=env if env is not None else os.environ.copy(),
        stdin=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if mergeStderr else subprocess.PIPE,
        creationflags=creationflags,
        bufsize=0,
    )


def run(command, cwd=None, env=None, timeout=None, encoding=None, errors='replace',
        mergeStderr=False, hideWindow=True, clean=True, inputBytes=None):
    proc = _popen(command, cwd=cwd, env=env, hideWindow=hideWindow, mergeStderr=mergeStderr)

    timedOut = False
    try:
        out, err = proc.communicate(inputBytes, timeout=timeout)
    except subprocess.TimeoutExpired:
        timedOut = True
        proc.kill()
        out, err = proc.communicate()

    enc = encoding or detectEncoding(out or err or b'')
    stdout = decodeOutput(out, enc, errors)
    stderr = decodeOutput(err, enc, errors)
    if clean:
        stdout = stripAnsi(stdout)
        stderr = stripAnsi(stderr)
    return Result(command, proc.returncode, stdout, stderr, enc, timedOut)


def _powershellCapture(script, env, cwd=None, timeout=None):
    proc = subprocess.Popen(
        ['powershell.exe', '-NoProfile', '-NonInteractive',
         '-ExecutionPolicy', 'Bypass', '-Command', script],
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=createNoWindow if _isWindows else 0,
    )
    timedOut = False
    try:
        raw, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timedOut = True
        proc.kill()
        raw, err = proc.communicate()
    return raw, err, proc.returncode, timedOut


def _powershellEnv(batPath, encoding):
    env = os.environ.copy()
    env['WINRUN_BATCH'] = batPath
    env['WINRUN_INPUT_ENCODING'] = encoding
    return env


def _streamPump(stream, encoding, errors, callback, chunks, clean):
    if stream is None:
        return
    decoder = codecs.getincrementaldecoder(encoding)(errors)

    def emit(text):
        if not text:
            return
        if clean:
            text = stripAnsi(text)
        if not text:
            return
        chunks.append(text)
        if callback is not None:
            try:
                callback(text)
            except Exception:
                pass

    try:
        while True:
            chunk = stream.read(_streamChunk)
            if not chunk:
                break
            emit(decoder.decode(chunk))
        emit(decoder.decode(b'', True))
    except (OSError, ValueError):
        pass


def _runStream(command, cwd=None, encoding=None, errors='replace', timeout=None,
               clean=True, onOutput=None, onError=None):
    proc = _popen(command, cwd=cwd, hideWindow=True, mergeStderr=False)
    enc = encoding or systemEncoding()
    outChunks, errChunks = [], []
    threads = [
        threading.Thread(target=_streamPump, daemon=True,
                         args=(proc.stdout, enc, errors, onOutput, outChunks, clean)),
        threading.Thread(target=_streamPump, daemon=True,
                         args=(proc.stderr, enc, errors, onError, errChunks, clean)),
    ]
    for thread in threads:
        thread.start()

    timedOut = False
    try:
        returncode = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timedOut = True
        proc.kill()
        returncode = proc.wait()
    for thread in threads:
        thread.join(_streamJoinTimeout)

    stdout = ''.join(outChunks)
    stderr = ''.join(errChunks)
    return Result(command, returncode, stdout, stderr, 'utf-8', timedOut)


def runUtf8(command, encoding=None, cwd=None, timeout=None, errors='replace', fallback=True,
            onOutput=None, onError=None):
    if onOutput is not None or onError is not None:
        try:
            return _runStream(command, cwd=cwd, encoding=encoding, errors=errors,
                              timeout=timeout, onOutput=onOutput, onError=onError)
        except OSError:
            if not fallback:
                raise

    batPath = writeBat(command)
    script = (
        "$ErrorActionPreference='Continue';"
        "try { [Console]::OutputEncoding = [Text.Encoding]::GetEncoding($env:WINRUN_INPUT_ENCODING) } catch { };"
        "$out = [string](& $env:WINRUN_BATCH 2>&1 | Out-String);"
        "try { [Console]::OutputEncoding = (New-Object Text.UTF8Encoding($false)) } catch { };"
        "[Console]::Out.Write($out);"
        "[Console]::Out.Flush();"
        "exit $LASTEXITCODE"
    )
    env = _powershellEnv(batPath, encoding or systemEncoding())

    try:
        raw, err, returncode, timedOut = _powershellCapture(script, env, cwd=cwd, timeout=timeout)
    except OSError:
        if fallback:
            return run(command, cwd=cwd, timeout=timeout, encoding=encoding, errors=errors)
        raise
    finally:
        try:
            os.remove(batPath)
        except OSError:
            pass

    if not raw.strip():
        if fallback:
            return run(command, cwd=cwd, timeout=timeout, encoding=encoding, errors=errors)
        text = decodeOutput(err or b'', systemEncoding(), errors)
        return Result(command, returncode, text, '', 'utf-8', timedOut)

    text = raw.decode('utf-8', errors='replace')
    if text.startswith('\ufeff'):
        text = text[1:]
    stderr = decodeOutput(err or b'', systemEncoding(), errors)
    return Result(command, returncode, stripAnsi(text), stderr, 'utf-8', timedOut)