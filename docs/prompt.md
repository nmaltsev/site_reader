Design a web application that will proxying uses requests:

Use this function for html code processing:
```
from typing import Optional

STRIP_TAGS = {"div", "span"}
PRESERVE_ATTRIBUTES = ('lang=',)
RAW_TAGS = {"script", "style", "template"}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr",
    "img", "input", "link", "meta", "param",
    "source", "track", "wbr"
}
TAG_LETTERS = '_-qwertyuiopasdfghjklzxcvbnm'
# host: str,
# path: str,
# query: str = "",
# scheme: str = "https",
def filter_html(
    html: str,
    handler = None, 
    preserve_comments: bool = True,
    preserve_cdata: bool = True,
    debug=False
) -> str:
    length = len(html)
    result = ''
    pos = 0
    next_pos = pos
    preserve_tag_stack = [] # lang=, [tag, nesting_level]
    skip_tag_stack = [] # script/style/template, [tag, nesting_level]
    while True:
        next_pos = html.find('<', pos)
        if next_pos > -1:
            # TODO
            if not skip_tag_stack:
                result += html[pos:next_pos]
            if html[next_pos:next_pos+9].upper() == '<![CDATA[':
                # Process: <![CDATA[cdata contnet]]>
                end_pos = html.find(']]>', next_pos)
                if end_pos < 0:
                    # end of document, tag was not closed
                    pos = length
                    break
                else:
                    cdata_fragment = html[next_pos:end_pos+3]
                    if debug: print(f"CDATA [{cdata_fragment}] {preserve_cdata}")
                    if preserve_cdata and not skip_tag_stack:
                        result += cdata_fragment
                    pos = end_pos + 3
            elif html[next_pos:next_pos+4] == '<!--':
                # Porcess: <!-- -->
                end_pos = html.find('-->', next_pos)
                if end_pos < 0:
                    # end of document, tag was not closed
                    pos = length
                    break
                else:
                    comment_fragment = html[next_pos:end_pos+3]
                    if debug: print(f"Comment [{comment_fragment}]")
                    if preserve_comments and not skip_tag_stack:
                        result += comment_fragment
                    pos = end_pos + 3
            elif (html[next_pos+1] in '/' + TAG_LETTERS and html[next_pos+2] in '0123456789/> \t' + TAG_LETTERS):
                # validate the tag by the 2 leading characters: a/ or /a or aa or a0; the second condition permits a_,a/,a>
                end_pos = html.find('>', next_pos)
                if end_pos < 0:
                    # end of document, tag was not closed
                    if not skip_tag_stack:
                        result += '<' + html[next_pos+1:]
                    pos = length
                    break
                else:
                    raw_tag = html[next_pos+1:end_pos]
                    raw_tag_l = raw_tag.lower()
                    if debug: print(f"[{raw_tag}]")
                    # process tag filtration
                    closing = raw_tag_l.startswith('/')
                    self_closing = raw_tag_l.endswith('/')
                    if closing:
                        tag = raw_tag_l[1:].strip()
                    else:
                        tag = raw_tag_l[:-1] if self_closing else raw_tag_l
                    tag = tag.split(' ', 1)[0].split('\t', 1)[0]
                            
                    if not closing:
                        # opening tag
                        attributes = raw_tag_l[len(tag):]
                        # ignore nesting template/script/style
                        if tag in RAW_TAGS:
                            if not self_closing:
                                if skip_tag_stack and skip_tag_stack[-1][0] == tag:
                                    skip_tag_stack[-1][1] += 1
                                else:
                                    skip_tag_stack.append([tag, 1])
                        elif not skip_tag_stack:
                            if tag in STRIP_TAGS:
                                # preserve tags with lang=
                                if any(attr in attributes for attr in PRESERVE_ATTRIBUTES):
                                    preserve_tag_stack.append([tag, 1])
                                    result += '<' + (raw_tag if handler is None else handler(tag, attributes, raw_tag)) + '>'
                                elif preserve_tag_stack and preserve_tag_stack[-1][0] == tag:
                                    preserve_tag_stack[-1][1] += 1
                            else:
                                result += '<' + (raw_tag if handler is None else handler(tag, attributes, raw_tag)) + '>'
                    else:
                        # a closing tag
                        if skip_tag_stack:
                            # ignore nested content until matching raw tag closes
                            if skip_tag_stack[-1][0] == tag:
                                skip_tag_stack[-1][1] -= 1
                                if skip_tag_stack[-1][1] == 0:
                                    skip_tag_stack.pop()
                        elif tag in RAW_TAGS:
                            pass
                        elif tag in STRIP_TAGS:
                            # preserve matching closing tag
                            if preserve_tag_stack and preserve_tag_stack[-1][0] == tag:
                                preserve_tag_stack[-1][1] -= 1
                                if preserve_tag_stack[-1][1] == 0:
                                    preserve_tag_stack.pop()
                                    result += '<' + raw_tag + '>'
                        else:
                            result += '<' + raw_tag + '>'
                    pos = end_pos + 1
            else:
                if not skip_tag_stack:
                    result += html[next_pos]
                pos = next_pos + 1
        else:
            break
    if not skip_tag_stack:
        result += html[pos:length]
    return result

```

Use this code for processing html pages.
```
import re
import base64
from html import unescape
from typing import Optional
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
```

Example:
```
import sys
import math
# from src.filter import filter_html
from src.filter3 import filter_html
from src.utils import extract_absolute_url

if __name__ == '__main__':
    file_path = sys.argv[1]
    print('process: ', file_path)
    base = ("https", "example.com", "/", "")

    def handler(tag:str, attributes: str, raw_tag: str):
        if tag == 'a' or tag == 'form':
            print(f'{tag=} {attributes=} {raw_tag=}')
            # return raw_tag
            fixed_attributes = extract_absolute_url(attributes, base, True)
            return tag + fixed_attributes
        elif tag == 'img':
            fixed_attributes = extract_absolute_url(attributes, base)
            return tag + fixed_attributes
        else:
            return raw_tag
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            content = file.read()
            processed_html = filter_html(content, handler, False, False)
            # processed_html = filter_html(content)
            input_len = math.floor(len(content))
            output_len = math.floor(len(processed_html))
            profit = (100 * (len(content) - len(processed_html)) / len(content)) if len(content) > 0 else 0
            print(f"input {input_len}k; output {output_len}k; improvement: {profit}%")
            with open(file_path + '_result.html', "w", encoding="utf-8") as file:
                file.write(processed_html)
                
    except FileNotFoundError:
        print("File not found!")
    except Exception as e:
        print(f"Error: {e}")

```


Pages:
1. `get /` opens a page with a form containg controls:
- input for Link
- submit button
- on submit navigate user to /view?link=<encodeURIComponent(url)>; send the form without js code

2. `get /view?link=<encodeURIComponent(url)>`
	- This handle requests the provided url.
	- process it on the fly using the function; 
	- convert <a ... href=""> , <form action=""> to the proxy links: restore the link to the absolute and transfrom to /view?link=)
	- convert <img ...src="">: restore the link to the absolute
   - check the page content type; process text/html pages only; others content type documents process as usual.

On proxying forms the /view handler (`<form action="/view?link=<encodeURIComponent(url)>">`) the app must forwarding all form fields to the originalserver and return to user the processed document cappable for normal usage.

- use Flask, the port number is 5000
- provide a makefile that will create  venv, install dependencies and start the application	
- the /view handler must save the processing document and the filtered result in debug/<ts>_<encodeURIComponent(url)>_request.html , debug/<ts>_<encodeURIComponent(url)>_response.html
- encodeURIComponent is a python equivalent of the js encodeURIComponent function
- properly detect the page encoding (the document might be in french)

- HTTP and HTTPS upstream pages.
- On-the-fly HTML filtering using your filter_html() implementation.
- Absolute URL restoration for links, forms, and images.
- GET and POST form submission, including forwarding submitted fields to the original server.
- Correct handling of HTML encodings, including French pages using UTF-8, ISO-8859-1, and Windows-1252.
- Unmodified forwarding of non-HTML documents.
- Request and processed-response debugging files.
- A form on / that works without JavaScript.