"""Fixed HTTPS destinations for credentials supplied through the console."""

import re
from urllib.parse import urlsplit

from mimico.egress import public_hostname


def endpoint(value):
    url = urlsplit(value)
    if (
        not url.hostname
        or not public_hostname(url.hostname)
        or value != f"https://{url.hostname}{url.path}"
        or not re.fullmatch(r"[A-Za-z0-9_./~-]*", url.path)
        or "//" in url.path
        or set(url.path.split("/")) & {".", ".."}
    ):
        raise ValueError("Use a fixed public HTTPS URL without credentials or query")
    return url
