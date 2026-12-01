
def filter_html(
    html: str,
    preserve_comments: bool = True,
    preserve_cdata: bool = True
) -> str:

    length = len(html)
    result = []
    i = 0

    skip_stack = []
    preserve_stack = []

    skip_tags = {"template", "script", "style"}
    strip_tags = {"div", "span"}

    void_tags = {
        "area", "base", "br", "col", "embed", "hr",
        "img", "input", "link", "meta", "param",
        "source", "track", "wbr"
    }

    def valid_name(name):
        if not name:
            return False

        for c in name:
            if not (
                'a' <= c.lower() <= 'z'
                or '0' <= c <= '9'
                or c in '-_'
            ):
                return False

        return True

    def find_tag_end(pos):
        quote = None

        while pos < length:
            c = html[pos]

            if quote:
                if c == quote:
                    quote = None
            elif c in ("'", '"'):
                quote = c
            elif c == '>':
                return pos

            pos += 1

        return -1

    def parse_tag(start, end):
        content = html[start + 1:end]

        pos = 0
        n = len(content)

        while pos < n and content[pos] in ' \t\r\n':
            pos += 1

        closing = False

        if pos < n and content[pos] == '/':
            closing = True
            pos += 1

        name_start = pos

        while pos < n:
            c = content[pos]

            if not (
                'a' <= c.lower() <= 'z'
                or '0' <= c <= '9'
                or c in '-_'
            ):
                break

            pos += 1

        name = content[name_start:pos]

        if not valid_name(name):
            return None

        # Tag name must be followed by whitespace, '/', or end.
        if pos < n and content[pos] not in ' \t\r\n/':
            return None

        attributes = content[pos:].strip()

        self_closing = False

        if not closing and attributes.endswith('/'):
            self_closing = True
            attributes = attributes[:-1].rstrip()

        if closing:
            # Closing tags cannot contain attributes.
            if attributes:
                return None

        return (
            name.lower(),
            attributes,
            closing,
            self_closing
        )

    def find_raw_close(tag, pos):
        """Find the matching closing script/style tag."""

        needle = '</' + tag
        lower_html = html.lower()

        while True:
            close = lower_html.find(needle, pos)

            if close == -1:
                return -1, -1

            end = find_tag_end(close + len(needle))

            if end == -1:
                return -1, -1

            parsed = parse_tag(close, end)

            if parsed and parsed[0] == tag and parsed[2]:
                return close, end

            pos = close + len(needle)

    while i < length:

        # Text.
        if html[i] != '<':
            if not skip_stack:
                result.append(html[i])

            i += 1
            continue

        # HTML comments.
        if html.startswith('<!--', i):
            end = html.find('-->', i + 4)

            if end == -1:
                if not skip_stack and preserve_comments:
                    result.append(html[i:])
                break

            if not skip_stack and preserve_comments:
                result.append(html[i:end + 3])

            i = end + 3
            continue

        # CDATA.
        if html.startswith('<![CDATA[', i):
            end = html.find(']]>', i + 9)

            if end == -1:
                if not skip_stack and preserve_cdata:
                    result.append(html[i:])
                break

            if not skip_stack and preserve_cdata:
                result.append(html[i:end + 3])

            i = end + 3
            continue

        # DOCTYPE and other declarations.
        if html.startswith('<!', i) or html.startswith('<?', i):
            end = find_tag_end(i + 2)

            if end == -1:
                if not skip_stack:
                    result.append(html[i:])
                break

            if not skip_stack:
                result.append(html[i:end + 1])

            i = end + 1
            continue

        # Find tag boundary, respecting quoted attributes.
        end = find_tag_end(i + 1)

        if end == -1:
            if not skip_stack:
                result.append(html[i:])
            break

        parsed = parse_tag(i, end)

        # Invalid tag-like content is ordinary text.
        if parsed is None:
            if not skip_stack:
                result.append('<')

            i += 1
            continue

        tag, attributes, closing, self_closing = parsed
        original = html[i:end + 1]

        # Closing tags.
        if closing:

            if skip_stack:
                if tag == skip_stack[-1]:
                    skip_stack.pop()

            elif preserve_stack:
                result.append(original)

                if tag == preserve_stack[-1]:
                    preserve_stack.pop()

            elif tag not in strip_tags:
                result.append(original)

            i = end + 1
            continue

        # Void and self-closing elements.
        if self_closing or tag in void_tags:
            if not skip_stack:
                result.append(original)

            i = end + 1
            continue

        # Inside a preserved contenteditable element.
        if preserve_stack:
            result.append(original)
            preserve_stack.append(tag)

            i = end + 1
            continue

        # Preserve contenteditable elements.
        if 'contenteditable' in attributes.lower():
            result.append(original)
            preserve_stack.append(tag)

            i = end + 1
            continue

        # Remove nested templates.
        if tag == 'template':
            skip_stack.append(tag)
            i = end + 1
            continue

        # Remove script/style including their raw contents.
        if tag in ('script', 'style'):
            _, close_end = find_raw_close(tag, end + 1)

            if close_end == -1:
                break

            i = close_end + 1
            continue

        # Remove div/span opening tags.
        if tag in strip_tags:
            i = end + 1
            continue

        # Keep all other tags.
        result.append(original)
        i = end + 1

    return ''.join(result)
