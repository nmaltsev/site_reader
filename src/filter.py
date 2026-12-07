
strip_tags = {"div", "span"}
raw_tags = {"script", "style", "template"}

void_tags = {
    "area", "base", "br", "col", "embed", "hr",
    "img", "input", "link", "meta", "param",
    "source", "track", "wbr"
}


def filter_html(
    html: str,
    page_url:Optional[tuple[str, str, str, str]] = None, 
    preserve_comments: bool = True,
    preserve_cdata: bool = True,
    debug=True
) -> str:
    length = len(html)
    result = ''
    pos = 0
    next_pos = pos
    level = 0
    preserve = True

    # Stack of suppressed tags (script/style/template).
    suppressed = []

    # Stack of div/span tags and whether their opening tag is preserved.
    strip_stack = []

    def find_tag_end(start):
        """Find > outside quoted attribute values."""
        quote = None
        i = start + 1

        while i < length:
            ch = html[i]

            if quote:
                if ch == quote:
                    quote = None
            elif ch == '"' or ch == "'":
                quote = ch
            elif ch == '>':
                return i

            i += 1

        return -1

    def parse_tag(raw):
        """Return (name, closing, self_closing, has_lang)."""
        raw = raw.strip()

        if not raw:
            return None, False, False, False

        closing = raw.startswith('/')

        if closing:
            raw = raw[1:].lstrip()

        self_closing = raw.endswith('/')
        if self_closing:
            raw = raw[:-1].rstrip()

        i = 0
        while i < len(raw) and not raw[i].isspace() and raw[i] != '/':
            i += 1

        tag = raw[:i].lower()
        attributes = raw[i:]

        # Parse attributes without regular expressions.
        has_lang = False
        i = 0

        while i < len(attributes):
            while i < len(attributes) and attributes[i].isspace():
                i += 1

            if i >= len(attributes):
                break

            start = i

            while (
                i < len(attributes)
                and not attributes[i].isspace()
                and attributes[i] not in '=/'
            ):
                i += 1

            attr_name = attributes[start:i].lower()

            if not attr_name:
                i += 1
                continue

            while i < len(attributes) and attributes[i].isspace():
                i += 1

            if i < len(attributes) and attributes[i] == '=':
                i += 1

                while i < len(attributes) and attributes[i].isspace():
                    i += 1

                if i < len(attributes) and attributes[i] in ('"', "'"):
                    quote = attributes[i]
                    i += 1

                    while i < len(attributes) and attributes[i] != quote:
                        i += 1

                    if i < len(attributes):
                        i += 1
                else:
                    while (
                        i < len(attributes)
                        and not attributes[i].isspace()
                    ):
                        i += 1

            if attr_name == 'lang':
                has_lang = True

        return tag, closing, self_closing, has_lang

    while True:
        next_pos = html.find('<', pos)

        if next_pos > -1:
            # Append text before the next tag only when not suppressed.
            if not suppressed:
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

                    if debug:
                        print(f"CDATA [{cdata_fragment}] {preserve_cdata}")

                    if preserve_cdata and not suppressed:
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

                    if debug:
                        print(f"Comment [{comment_fragment}]")

                    if preserve_comments and not suppressed:
                        result += comment_fragment

                    pos = end_pos + 3

            elif (
                next_pos + 2 < length
                and html[next_pos+1] in '/_-qwertyuiopasdfghjklzxcvbnm'
                and html[next_pos+2] in '_-0123456789qwertyuiopasdfghjklzxcvbnm'
            ):
                # validate the tag by the 2 leading characters

                end_pos = find_tag_end(next_pos)

                if end_pos < 0:
                    # end of document, tag was not closed
                    pos = length
                    break

                else:
                    raw_tag = html[next_pos+1:end_pos]
                    raw_tag_l = raw_tag.lower()

                    if debug:
                        print(f"[{raw_tag}]")

                    tag, closing, self_closing, has_lang = parse_tag(raw_tag)

                    if debug:
                        print(
                            f"{tag=} {closing=} "
                            f"{self_closing=} {has_lang=}"
                        )

                    if suppressed:
                        # Inside script/style/template:
                        # only recognize nested occurrences of the
                        # currently suppressed tag.

                        current = suppressed[-1]

                        if tag == current:
                            if closing:
                                suppressed.pop()
                            elif not self_closing:
                                suppressed.append(tag)

                    else:
                        # TODO process tag filtration
                        # TODO ignore nesting template/script/style
                        # TODO preserve tags with `lang=`

                        if tag in raw_tags:
                            if not closing and not self_closing:
                                suppressed.append(tag)

                        elif tag in strip_tags:
                            if not closing:
                                keep_tag = has_lang

                                if not self_closing:
                                    strip_stack.append((tag, keep_tag))

                                if keep_tag:
                                    result += html[next_pos:end_pos+1]

                            else:
                                keep_tag = False

                                # Find the matching opening div/span.
                                for i in range(len(strip_stack) - 1, -1, -1):
                                    if strip_stack[i][0] == tag:
                                        _, keep_tag = strip_stack[i]
                                        del strip_stack[i:]
                                        break

                                if keep_tag:
                                    result += html[next_pos:end_pos+1]

                        else:
                            # Preserve all other HTML tags.
                            result += html[next_pos:end_pos+1]

                    pos = end_pos + 1

            else:
                if not suppressed:
                    result += html[next_pos]

                pos = next_pos + 1

        else:
            break

    if not suppressed:
        result += html[pos:length]

    return result
