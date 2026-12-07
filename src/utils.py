import re
from html import unescape
from typing import Optional, Tuple
from urllib.parse import urljoin, urlunsplit, quote, unquote

def encode_uri_component(s: str) -> str:
    """Python equivalent of JavaScript encodeURIComponent."""
    return quote(s, safe="!~*'()")


def decode_uri_component(s: str) -> str:
    """Python equivalent of JavaScript decodeURIComponent."""
    return unquote(s)


def extract_absolute_url(
    attributes: str,
    url: Optional[tuple[str, str, str, str]] = None,
    proxy_pass: bool = False,
) -> str:
    match = re.search(
        r'\b(href|action|src)\s*=\s*(["\'])(.*?)\2',
        attributes,
        re.IGNORECASE,
    )

    if not match or not match.group(3) or url is None:
        return attributes

    value = unescape(match.group(3))

    # Preserve non-HTTP schemes
    if re.match(r'^[a-z][a-z0-9+.-]*:', value, re.IGNORECASE):
        return attributes

    scheme, host, path, query = url
    base_url = urlunsplit((scheme, host, path or "/", query or "", ""))

    absolute_url = urljoin(base_url, value)

    if proxy_pass:
        encoded_url = encode_uri_component(absolute_url.encode("utf-8"))
        absolute_url = f"/view?link={encoded_url}"

    return (
        attributes[:match.start(3)]
        + absolute_url
        + attributes[match.end(3):]
    )