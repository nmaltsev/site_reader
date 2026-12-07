
import re
import ipaddress
import socket
import codecs
import hashlib

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin, quote

import requests

from flask import Flask, request, Response, render_template
from charset_normalizer import from_bytes

from filter import filter_html
from utils import extract_absolute_url


app = Flask(__name__)

DEBUG_DIR = Path("debug")
DEBUG_DIR.mkdir(exist_ok=True)

TIMEOUT = 20
MAX_RESPONSE_SIZE = 25 * 1024 * 1024
MAX_REDIRECTS = 5


# ---------------------------------------------------------
# URL validation
# ---------------------------------------------------------

def validate_url(url: str) -> str:
    if not url or len(url) > 8000:
        raise ValueError("Invalid URL")

    parsed = urlsplit(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only HTTP and HTTPS URLs are supported")

    if not parsed.hostname:
        raise ValueError("Missing hostname")

    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not supported")

    try:
        addresses = socket.getaddrinfo(
            parsed.hostname,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                raise ValueError(
                    "Access to private network addresses is prohibited"
                )

    except socket.gaierror:
        raise ValueError("Unable to resolve hostname")

    return url


# ---------------------------------------------------------
# HTTP fetching
# ---------------------------------------------------------

def fetch_url(url: str):
    session = requests.Session()

    session.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; HTMLProxy/1.0)",
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    })

    current_url = url

    for _ in range(MAX_REDIRECTS + 1):

        validate_url(current_url)

        response = session.get(
            current_url,
            timeout=TIMEOUT,
            allow_redirects=False,
            stream=True,
        )

        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("Location")
            response.close()

            if not location:
                raise ValueError("Invalid redirect")

            current_url = urljoin(current_url, location)
            continue

        content = bytearray()

        try:
            for chunk in response.iter_content(chunk_size=65536):
                if chunk:
                    content.extend(chunk)

                if len(content) > MAX_RESPONSE_SIZE:
                    raise ValueError(
                        "Response exceeds maximum allowed size"
                    )

        except Exception:
            response.close()
            raise

        return response, bytes(content), current_url

    raise ValueError("Too many redirects")


# ---------------------------------------------------------
# Character encoding detection
# ---------------------------------------------------------

def detect_encoding(content: bytes, content_type: str) -> str:

    # 1. BOM detection (UTF-32 must precede UTF-16)
    if content.startswith(b"\x00\x00\xfe\xff"):
        return "utf-32"

    if content.startswith(b"\xff\xfe\x00\x00"):
        return "utf-32"

    if content.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"

    if content.startswith(b"\xff\xfe"):
        return "utf-16"

    if content.startswith(b"\xfe\xff"):
        return "utf-16"

    # 2. HTTP Content-Type charset
    match = re.search(
        r'charset\s*=\s*["\']?([^;"\'\s]+)',
        content_type,
        re.IGNORECASE,
    )

    if match:
        try:
            return codecs.lookup(match.group(1)).name
        except LookupError:
            pass

    # 3. HTML meta charset
    head = content[:8192].decode("ascii", errors="ignore")

    patterns = [
        r'<meta[^>]+charset\s*=\s*["\']?\s*([a-zA-Z0-9._-]+)',
        r'<meta[^>]+content\s*=\s*["\'][^"\']*charset\s*=\s*([a-zA-Z0-9._-]+)',
    ]

    for pattern in patterns:
        match = re.search(pattern, head, re.IGNORECASE)

        if match:
            try:
                return codecs.lookup(match.group(1)).name
            except LookupError:
                pass

    # 4. Statistical encoding detection
    result = from_bytes(content).best()

    if result and result.encoding:
        return result.encoding

    # 5. Fallback
    return "utf-8"


# ---------------------------------------------------------
# Debug file management
# ---------------------------------------------------------

def save_debug_files(
    url: str,
    original: bytes,
    processed: bytes,
):

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    encoded_url = quote(
        url,
        safe="-_.!~*'()",
    )

    # Prevent filesystem filename-length limitations.
    if len(encoded_url) > 180:
        suffix = hashlib.sha256(
            url.encode("utf-8")
        ).hexdigest()[:16]

        encoded_url = encoded_url[:150] + "_" + suffix

    prefix = DEBUG_DIR / f"{timestamp}_{encoded_url}"

    (Path(str(prefix) + "_request.html")).write_bytes(original)

    (Path(str(prefix) + "_response.html")).write_bytes(processed)


# ---------------------------------------------------------
# HTML processing
# ---------------------------------------------------------

def process_html(
    content: bytes,
    content_type: str,
    url: str,
) -> tuple[bytes, str]:

    encoding = detect_encoding(content, content_type)

    document = content.decode(
        encoding,
        errors="replace",
    )

    parsed = urlsplit(url)

    base = (
        parsed.scheme,
        parsed.netloc,
        parsed.path or "/",
        parsed.query,
    )

    def handler(tag: str, attributes: str, raw_tag: str):

        if tag in ("a", "form"):
            fixed_attributes = extract_absolute_url(
                attributes,
                base,
                proxy_pass=True,
            )

            return tag + fixed_attributes

        elif tag == "img":
            fixed_attributes = extract_absolute_url(
                attributes,
                base,
                proxy_pass=False,
            )

            return tag + fixed_attributes

        return raw_tag

    processed = filter_html(
        document,
        handler=handler,
        preserve_comments=False,
        preserve_cdata=False,
    )

    return processed.encode(
        encoding,
        errors="replace",
    ), encoding


# ---------------------------------------------------------
# Routes
# ---------------------------------------------------------

@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")



@app.route("/view", methods=[
    "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"
])
def view():

    link = request.args.get("link", "").strip()

    if not link:
        return Response(
            "Missing link parameter",
            status=400,
            mimetype="text/plain",
        )

    response = None

    try:
        validate_url(link)

        # Preserve the incoming HTTP method.
        method = request.method

        # Preserve query parameters separately from the proxy URL.
        # The 'link' parameter itself must not be forwarded.
        query_params = request.args.to_dict(flat=False)
        query_params.pop("link", None)

        # Forward request headers selectively.
        headers = {
            "User-Agent": request.headers.get(
                "User-Agent",
                "Mozilla/5.0"
            ),
            "Accept": request.headers.get("Accept", "*/*"),
        }

        content_type = request.content_type

        if content_type:
            headers["Content-Type"] = content_type

        # Forward body for POST, PUT, PATCH and DELETE.
        body = request.get_data() if method in (
            "POST", "PUT", "PATCH", "DELETE"
        ) else None

        session = requests.Session()

        response = session.request(
            method=method,
            url=link,
            params=query_params,
            data=body,
            headers=headers,
            timeout=TIMEOUT,
            allow_redirects=True,
            stream=False,
        )

        content = response.content

        response_content_type = response.headers.get(
            "Content-Type",
            "application/octet-stream",
        )

        is_html = (
            "text/html" in response_content_type.lower()
            or "application/xhtml+xml" in response_content_type.lower()
        )

        if is_html:

            processed, encoding = process_html(
                content,
                response_content_type,
                response.url,
            )

            save_debug_files(
                response.url,
                content,
                processed,
            )

            return Response(
                processed,
                status=response.status_code,
                content_type=f"text/html; charset={encoding}",
            )

        return Response(
            content,
            status=response.status_code,
            content_type=response_content_type,
        )

    except ValueError as exc:
        return Response(
            str(exc),
            status=400,
            mimetype="text/plain",
        )

    except requests.RequestException as exc:
        return Response(
            f"Unable to fetch URL: {exc}",
            status=502,
            mimetype="text/plain",
        )

    except Exception as exc:
        app.logger.exception("Processing error")

        return Response(
            f"Processing error: {exc}",
            status=500,
            mimetype="text/plain",
        )

    finally:
        if response is not None:
            response.close()


# ---------------------------------------------------------
# Application entry point
# ---------------------------------------------------------

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
    )
