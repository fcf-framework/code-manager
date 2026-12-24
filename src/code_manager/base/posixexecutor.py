import codecs
import locale
import os
import re
import signal
import subprocess
import threading

streamChunk = 1024
streamJoinTimeout = 5.0

_ansiRe = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)')
_cyrillicRe = re.compile(r'[\u0400-\u04FF]')
_boxChars = set('░▒▓│┤╡╢╖╕╣║╗╝╜╛┐└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀')

_systemEncoding = None


def systemEncoding():
    global _systemEncoding
    if _systemEncoding is None:
        try:
            _systemEncoding = locale.getpreferredencoding(False) or 'utf-8'
        except Exception:
            _systemEncoding = 'utf-8'
    return _systemEncoding


def encodingCandidates():
    names = []
    for name in (systemEncoding(), 'utf-8', 'cp1251'):
        try:
            codecs.lookup(name)
        except (LookupError, ValueError):
            continue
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
        return ' '.join(str(part) for part in command)
    return str(command)


def _shell():
    return os.environ.get('SHELL') or '/bin/sh'


def _popen(command, cwd=None, env=None, mergeStderr=False, stdin=subprocess.DEVNULL):
    line = _toCommandLine(command)
    return subprocess.Popen(
        [_shell(), '-c', line],
        cwd=cwd,
        env=env if env is not None else os.environ.copy(),
        stdin=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if mergeStderr else subprocess.PIPE,
        bufsize=0,
        start_new_session=True,
    )


def _kill(proc):
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (OSError, AttributeError):
        try:
            proc.kill()
        except OSError:
            pass


def run(command, cwd=None, env=None, timeout=None, encoding=None, errors='replace',
        mergeStderr=False, clean=True, inputBytes=None):
    proc = _popen(command, cwd=cwd, env=env, mergeStderr=mergeStderr)

    timedOut = False
    try:
        out, err = proc.communicate(inputBytes, timeout=timeout)
    except subprocess.TimeoutExpired:
        timedOut = True
        _kill(proc)
        out, err = proc.communicate()

    enc = encoding or detectEncoding(out or err or b'')
    stdout = decodeOutput(out, enc, errors)
    stderr = decodeOutput(err, enc, errors)
    if clean:
        stdout = stripAnsi(stdout)
        stderr = stripAnsi(stderr)
    return Result(command, proc.returncode, stdout, stderr, enc, timedOut)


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
            chunk = stream.read(streamChunk)
            if not chunk:
                break
            emit(decoder.decode(chunk))
        emit(decoder.decode(b'', True))
    except (OSError, ValueError):
        pass


def _runStream(command, cwd=None, encoding=None, errors='replace', timeout=None,
               clean=True, onOutput=None, onError=None):
    proc = _popen(command, cwd=cwd, mergeStderr=False)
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
        _kill(proc)
        returncode = proc.wait()
    for thread in threads:
        thread.join(streamJoinTimeout)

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

    try:
        return run(command, cwd=cwd, timeout=timeout, encoding=encoding, errors=errors)
    except OSError:
        if fallback:
            raise
        text = decodeOutput(b'', systemEncoding(), errors)
        return Result(command, -1, text, '', 'utf-8', False)