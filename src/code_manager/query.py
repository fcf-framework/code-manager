from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from .debug import log

__all__ = ["joinUrl"]

def joinUrl(base, path):
    baseParts = urlsplit((base or "").strip())
    pathParts = urlsplit((path or "").strip())

    scheme = baseParts.scheme or pathParts.scheme
    netloc = baseParts.netloc or pathParts.netloc

    basePath = baseParts.path.rstrip("/")
    tailPath = pathParts.path.lstrip("/")
    joinedPath = "/".join(part for part in (basePath, tailPath) if part)

    if netloc and not joinedPath.startswith("/"):
        joinedPath = "/" + joinedPath

    queryItems = parse_qsl(baseParts.query, keep_blank_values=True)
    queryItems += parse_qsl(pathParts.query, keep_blank_values=True)

    return urlunsplit((scheme, netloc, joinedPath, urlencode(queryItems), ""))
