def has_preserved_attribute(attributes):
    attributes = attributes.lower()

    return (
        'contenteditable' in attributes
        or 'lang=' in attributes
    )

def filter_html(
    html: str,
    preserve_comments: bool = True,
    preserve_cdata: bool = True
) -> str:

    length = len(html)
    result = []
    i = 0

    template_depth = 0
    preserve_stack = []

    strip_tags = {"div", "span"}
    raw_tags = {"script", "style"}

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

        if pos < n and content[pos] not in ' \t\r\n/':
            return None

        attributes = content[pos:].strip()

        self_closing = False

        if not closing and attributes.endswith('/'):
            self_closing = True
            attributes = attributes[:-1].rstrip()

        if closing and attributes:
            return None

        return name.lower(), attributes, closing, self_closing

    def has_attribute(attributes, target):
        """Check an actual HTML attribute name."""
        pos = 0
        n = len(attributes)

        while pos < n:
            while pos < n and attributes[pos] in ' \t\r\n/':
                pos += 1

            start = pos

            while pos < n and attributes[pos] not in ' \t\r\n=/>':
                pos += 1

            if start == pos:
                pos += 1
                continue

            name = attributes[start:pos].lower()

            if name == target:
                return True

            while pos < n and attributes[pos] in ' \t\r\n':
                pos += 1

            if pos < n and attributes[pos] == '=':
                pos += 1

                while pos < n and attributes[pos] in ' \t\r\n':
                    pos += 1

                if pos < n and attributes[pos] in ("'", '"'):
                    quote = attributes[pos]
                    pos += 1

                    while pos < n and attributes[pos] != quote:
                        pos += 1

                    if pos < n:
                        pos += 1
                else:
                    while pos < n and attributes[pos] not in ' \t\r\n>':
                        pos += 1

        return False

    def find_raw_close(tag, pos):
        needle = '</' + tag
        lower_html = html.lower()

        while True:
            close = lower_html.find(needle, pos)

            if close == -1:
                return -1

            boundary = close + len(needle)

            if (
                boundary < length
                and html[boundary] not in ' \t\r\n/>'
            ):
                pos = boundary
                continue

            end = find_tag_end(boundary)

            if end == -1:
                return -1

            parsed = parse_tag(close, end)

            if parsed and parsed[0] == tag and parsed[2]:
                return end

            pos = boundary

    while i < length:

        # Text.
        if html[i] != '<':
            if template_depth == 0:
                result.append(html[i])

            i += 1
            continue

        # Comments.
        if html.startswith('<!--', i):
            end = html.find('-->', i + 4)

            if end == -1:
                if template_depth == 0 and preserve_comments:
                    result.append(html[i:])
                break

            if template_depth == 0 and preserve_comments:
                result.append(html[i:end + 3])

            i = end + 3
            continue

        # CDATA.
        if html.startswith('<![CDATA[', i):
            end = html.find(']]>', i + 9)

            if end == -1:
                if template_depth == 0 and preserve_cdata:
                    result.append(html[i:])
                break

            if template_depth == 0 and preserve_cdata:
                result.append(html[i:end + 3])

            i = end + 3
            continue

        # DOCTYPE and declarations.
        if html.startswith('<!', i) or html.startswith('<?', i):
            end = find_tag_end(i + 2)

            if end == -1:
                if template_depth == 0:
                    result.append(html[i:])
                break

            if template_depth == 0:
                result.append(html[i:end + 1])

            i = end + 1
            continue

        # Parse tag.
        end = find_tag_end(i + 1)

        if end == -1:
            if template_depth == 0:
                result.append(html[i:])
            break

        parsed = parse_tag(i, end)

        if parsed is None:
            if template_depth == 0:
                result.append('<')

            i += 1
            continue

        tag, attributes, closing, self_closing = parsed
        original = html[i:end + 1]

        # TEMPLATE handling.
        if tag == 'template' and not self_closing:
            if closing:
                if template_depth > 0:
                    template_depth -= 1
            else:
                template_depth += 1

            i = end + 1
            continue

        # Ignore everything inside templates.
        if template_depth > 0:
            i = end + 1
            continue

        # Closing tags.
        if closing:
            if preserve_stack:
                result.append(original)

                if tag == preserve_stack[-1]:
                    preserve_stack.pop()

            elif tag not in strip_tags:
                result.append(original)

            i = end + 1
            continue

        # Void/self-closing tags.
        if self_closing or tag in void_tags:
            result.append(original)
            i = end + 1
            continue

        # Inside contenteditable: preserve the entire subtree.
        if preserve_stack:
            result.append(original)
            preserve_stack.append(tag)

            i = end + 1
            continue

        # Preserve contenteditable and all descendants.
        if (
            has_attribute(attributes, 'contenteditable')
            and tag != 'html'
        ):
            result.append(original)
            preserve_stack.append(tag)

            i = end + 1
            continue

        # Preserve lang attribute, but continue filtering children.
        if (
            has_attribute(attributes, 'lang')
            and tag != 'html'
        ):
            result.append(original)
            i = end + 1
            continue

        # Remove script/style including their contents.
        if tag in raw_tags:
            raw_end = find_raw_close(tag, end + 1)

            if raw_end == -1:
                break

            i = raw_end + 1
            continue

        # Strip div/span wrappers.
        if tag in strip_tags:
            i = end + 1
            continue

        # Keep remaining tags.
        result.append(original)
        i = end + 1

    return ''.join(result)
