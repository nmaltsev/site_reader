
import re
from html import unescape
from typing import Optional
from urllib.parse import urljoin, urlunsplit, quote


def extract_absolute_url(
    attributes: str,
    url: Optional[tuple[str, str, str, str]] = None,
    proxy_pass: bool = False,
) -> str:

    if url is None:
        return attributes

    pattern = re.compile(
        r'\b(href|action|src)\s*=\s*(["\'])(.*?)\2',
        re.IGNORECASE | re.DOTALL,
    )

    scheme, host, path, query = url

    base_url = urlunsplit((
        scheme,
        host,
        path or "/",
        query or "",
        "",
    ))

    def replace(match):

        attribute = match.group(1).lower()
        original_value = match.group(3)

        value = unescape(original_value).strip()

        if not value:
            return match.group(0)

        # Preserve non-HTTP schemes.
        if re.match(
            r'^[a-z][a-z0-9+.-]*:',
            value,
            re.IGNORECASE,
        ):
            return match.group(0)

        if value.startswith("#"):
            return match.group(0)

        absolute_url = urljoin(base_url, value)

        if not absolute_url.startswith(("http://", "https://")):
            return match.group(0)

        if attribute in ("href", "action") and proxy_pass:

            # JavaScript encodeURIComponent equivalent.
            encoded_url = quote(
                absolute_url,
                safe="-_.!~*'()",
            )

            absolute_url = "/view?link=" + encoded_url

        absolute_url = (
            absolute_url
            .replace("&", "&amp;")
            .replace('"', "&quot;")
        )

        return (
            match.group(0)[:match.start(3) - match.start()]
            + absolute_url
            + match.group(0)[match.end(3) - match.start():]
        )

    return pattern.sub(replace, attributes)
