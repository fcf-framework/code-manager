import pathlib

def resolvePath(options, path):
    baseDir = pathlib.Path(options.directory)
    targetPath = pathlib.Path(path)
    if targetPath.is_absolute():
        return targetPath.resolve()
    else:
        return (baseDir / targetPath).resolve()

    return (pathlib.Path(options.directory) / pathlib.Path(path)).resolve()

def readFile(output, options, path):
    realPath = resolvePath(options, path)
    content  = ""
    try:
        with open(realPath, "r") as file:
            content += file.read()
    except FileNotFoundError:
        raise Exception( output.format("Error: The file '${{1}}$' was not found.", path) )
    except Exception as e:
        raise Exception( output.format("Error file reading '${{1}}$': An error occurred: ${{2}}$", path, e) )
    return content

def readFile(output, options, path):
    realPath = path
    if not (options is None):
        realPath = resolvePath(options, path)
    content  = ""
    try:
        with open(realPath, "r") as file:
            content += file.read()
    except FileNotFoundError:
        raise Exception( output.format("Error: The file '${{1}}$' was not found.", path) )
    except Exception as e:
        raise Exception( output.format("Error file reading '${{1}}$': An error occurred: ${{2}}$", path, e) )
    return content


def saveFileByScriptItem(options, scriptItem, savedFileName=""):
    fileName = scriptItem["param"].strip()
    content = scriptItem["content"].strip()
    if str(savedFileName) != "" and bool(savedFileName) != False and savedFileName != None:
        fileName = savedFileName
    directory = pathlib.Path(fileName).resolve().parent
    pathlib.Path(directory).mkdir(parents=True, exist_ok=True)
    with open(resolvePath(options, fileName), 'w') as file:
        file.write(content)

def saveFile(options, savedFileName, content):
    fileName = savedFileName
    directory = pathlib.Path(fileName).resolve().parent
    pathlib.Path(directory).mkdir(parents=True, exist_ok=True)
    with open(resolvePath(options, fileName), 'w') as file:
        file.write(content)


