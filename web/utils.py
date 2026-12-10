
import re
from html import unescape
from typing import Optional
from urllib.parse import urljoin, urlunsplit, urlsplit, quote, unquote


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
    # if re.match(r'^[a-z][a-z0-9+.-]*:', value, re.IGNORECASE):
    #     return attributes

    scheme, host, path, query = url
    base_url = urlunsplit((scheme, host, path or "/", query or "", ""))

    absolute_url = urljoin(base_url, value)

    if proxy_pass:
        # Encode the target URL into the proxy path.
        # Keep the upstream query string as the proxy query string.
        parts = urlsplit(absolute_url)

        absolute_url = (
            f"/view/{parts.scheme}/{parts.netloc}{parts.path}"
        )

        if parts.query:
            absolute_url += f"?{parts.query}"

    return (
        attributes[:match.start(3)]
        + absolute_url
        + attributes[match.end(3):]
    )
