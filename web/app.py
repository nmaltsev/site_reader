#!/usr/bin/env python3

import os
import re
import time
import requests
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
from flask import Flask, request, Response, render_template_string, redirect, url_for, render_template
from requests.structures import CaseInsensitiveDict
from filter_html import filter_html
from utils import (
    encode_uri_component,
    decode_uri_component,
    extract_absolute_url,
)

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Debug directory
# ---------------------------------------------------------------------------
DEBUG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug")
os.makedirs(DEBUG_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Encoding helpers – detect charset from Content-Type header or meta tags
# ---------------------------------------------------------------------------
CHARSET_RE = re.compile(
    r'charset\s*=\s*["\']?([a-zA-Z0-9_\-]+)',
    re.IGNORECASE,
)
META_CHARSET_RE = re.compile(
    r'<meta[^>]+charset\s*=\s*["\']?([a-zA-Z0-9_\-]+)',
    re.IGNORECASE,
)
META_HTTP_EQUIV_RE = re.compile(
    r'<meta[^>]+http-equiv\s*=\s*["\']?content-type["\']?[^>]+content\s*=\s*["\'][^"\']*charset\s*=\s*([a-zA-Z0-9_\-]+)',
    re.IGNORECASE,
)


def detect_encoding(content_type: str, raw_bytes: bytes) -> str:
    """
    Detect document encoding.
    Priority:
      1. charset from Content-Type header
      2. <meta charset="…">
      3. <meta http-equiv="Content-Type" content="…charset=…">
      4. fall back to utf-8 (with possible later retry)
    """
    # 1. Header
    if content_type:
        m = CHARSET_RE.search(content_type)
        if m:
            print(f'\t[etect_encoding] content_type {m.group(1).strip().lower()}')
            return m.group(1).strip().lower()

    # 2 & 3. Look inside the first 4 KB (enough for meta tags)
    head = raw_bytes[:4096].decode("ascii", errors="ignore")
    m = META_CHARSET_RE.search(head)
    if m:
        print(f'\t[etect_encoding] meta {m.group(1).strip().lower()}')
        return m.group(1).strip().lower()
    m = META_HTTP_EQUIV_RE.search(head)
    if m:
        print(f'\t[etect_encoding] META_HTTP_EQUIV {m.group(1).strip().lower()}')
        return m.group(1).strip().lower()

    return "utf-8"


def decode_content(raw_bytes: bytes, content_type: str) -> tuple[str, str]:
    """
    Decode bytes → unicode string, trying the detected encoding and
    a short list of common fallbacks (important for French pages).
    Returns (text, used_encoding).
    """
    encoding = detect_encoding(content_type, raw_bytes)
    print(f"\t[decode_content] {encoding=}")
    candidates = [encoding, "utf-8", "iso-8859-1", "windows-1252", "latin-1"]
    # deduplicate while preserving order
    seen = set()
    ordered = []
    for c in candidates:
        c = c.lower()
        if c not in seen:
            seen.add(c)
            ordered.append(c)

    for enc in ordered:
        try:
            return raw_bytes.decode(enc), enc
        except (UnicodeDecodeError, LookupError) as err:
            print(f"\tTest failed for {enc=} {err} {err.__class__}")
            print(repr(raw_bytes[:100]))
            continue

    # last resort – replace errors
    return raw_bytes.decode("utf-8", errors="replace"), "utf-8"


# ---------------------------------------------------------------------------
# Link / form rewriting handler used by filter_html
# ---------------------------------------------------------------------------
def make_handler(base_parts: tuple[str, str, str, str]):
    """
    base_parts = (scheme, host, path, query)
    """
    def handler(tag: str, attributes: str, raw_tag: str) -> str:
        tag_l = tag.lower()
        if tag_l in ("a", "form"):
            fixed = extract_absolute_url(attributes, base_parts, True)
            return tag + fixed
        if tag_l == "img":
            fixed = extract_absolute_url(attributes, base_parts)
            return tag + fixed
        # leave everything else untouched
        return raw_tag
    return handler


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/view", methods=["GET", "POST"])
def view():
    referer = request.headers.get("Referer", "")
    # 'Referer', 'http://localhost:5000/view?link=https%3A%2F%2Fduckduckgo.com%2F')
    print(f"[/VIEW] {request=} {request.method=} {request.args=} {request.form=} {request.headers=} {referer=}")
    raw_link = request.args.get("link") or request.form.get("link")
    if not raw_link:
        return "Missing link parameter", 400

    # link is always encodeURIComponent'd
    target_url = decode_uri_component(raw_link)
    print(f'{target_url=}')

    # Basic sanity
    parsed = urlparse(target_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return f"Invalid URL: {target_url!r}", 400

    # ------------------------------------------------------------------
    # 2. Forward the request (GET or POST) to the upstream server
    # ------------------------------------------------------------------
    # Collect parameters that must be forwarded (everything except our
    # own "link" control).  For GET forms the browser puts the fields
    # into the query string of the rewritten /view?link=… URL; for POST
    # they arrive in the request body.
    extra_params = {}
    for k, v in request.args.items():
        if k != "link":
            extra_params[k] = v
    if request.method == "POST":
        for k, v in request.form.items():
            if k != "link":
                extra_params[k] = v

    # Merge extra parameters into the target URL for GET, or send as
    # body for POST.  Preserve any query that already existed on the
    # original target.
    final_url = target_url
    data = None
    if request.method == "GET" and extra_params:
        # append / override query parameters
        p = urlparse(target_url)
        q = parse_qs(p.query, keep_blank_values=True)
        for k, v in extra_params.items():
            q[k] = [v]
        new_query = urlencode(q, doseq=True)
        final_url = urlunparse(p._replace(query=new_query))
    elif request.method == "POST":
        data = extra_params

    # Prepare headers – forward a minimal set, drop hop-by-hop
    headers = CaseInsensitiveDict()
    for name, value in request.headers:
        lname = name.lower()
        if lname in ("host", "content-length", "transfer-encoding",
                     "connection", "keep-alive", "proxy-authenticate",
                     "proxy-authorization", "te", "trailers", "upgrade"):
            continue
        headers[name] = value
    # Force a reasonable User-Agent if none present
    if "user-agent" not in headers:
        headers["User-Agent"] = (
            "Mozilla/5.0 (compatible; HTML-Proxy/1.0)"
        )

    try:
        print(f"{request.method=} {final_url=} {data=} {headers=}")
        upstream = requests.request(
            method=request.method,
            url=final_url,
            data=data,
            headers=headers,
            allow_redirects=True,
            timeout=30,
            stream=False,
        )
    except requests.RequestException as exc:
        return f"Upstream error: {exc}", 502

    content_type = upstream.headers.get("Content-Type", "")
    raw_body = upstream.content
    content_encoding = upstream.headers.get("Content-Encoding", "")
    print(f"\nUpstream {upstream.status_code} {content_type=} {content_encoding=}\n")
    print(upstream.headers.items())
    print(f"\nraw_body={raw_body[0:100]}\n")

    # ------------------------------------------------------------------
    # 3. Non-HTML → just forward unchanged
    # ------------------------------------------------------------------
    if "text/html" not in content_type.lower():
        # preserve original status and most headers
        resp = Response(raw_body, status=upstream.status_code)
        for k, v in upstream.headers.items():
            if k.lower() not in (
                "content-encoding", "transfer-encoding",
                "content-length", "connection",
            ):
                resp.headers[k] = v
        return resp

    # ------------------------------------------------------------------
    # 4. HTML → decode, filter, rewrite, save debug files
    # ------------------------------------------------------------------
    text, used_encoding = decode_content(raw_body, content_type)
    print(f"\ntext={text[0:10]} {used_encoding=}\n")

    # Build base parts for URL resolution
    # path should include the directory of the current page so relative
    # links resolve correctly
    path = parsed.path or "/"
    if not path.endswith("/"):
        # strip filename
        path = path.rsplit("/", 1)[0] + "/"
    base_parts = (
        parsed.scheme,
        parsed.netloc,
        path,
        parsed.query or "",
    )

    handler = make_handler(base_parts)
    processed = filter_html(
        text,
        handler=handler,
        preserve_comments=False,
        preserve_cdata=False,
    )

    # ------------------------------------------------------------------
    # 5. Debug dumps
    # ------------------------------------------------------------------
    ts = time.strftime("%Y%m%d_%H%M%S")
    safe_name = encode_uri_component(target_url)[:120]  # keep filename sane
    req_path = os.path.join(DEBUG_DIR, f"{ts}_{safe_name}_request.html")
    resp_path = os.path.join(DEBUG_DIR, f"{ts}_{safe_name}_response.html")

    try:
        with open(req_path, "w", encoding="utf-8") as f:
            f.write(text)
        with open(resp_path, "w", encoding="utf-8") as f:
            f.write(processed)
    except OSError:
        pass  # non-fatal

    # ------------------------------------------------------------------
    # 6. Return the processed document
    # ------------------------------------------------------------------
    resp = Response(processed, status=upstream.status_code)
    resp.headers["Content-Type"] = f"text/html; charset={used_encoding}"
    # copy a few useful headers
    for k in ("Cache-Control", "Expires", "Last-Modified"):
        if k in upstream.headers:
            resp.headers[k] = upstream.headers[k]
    return resp


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Use a non-privileged port for local development
    app.run(host="0.0.0.0", port=5000, debug=True)