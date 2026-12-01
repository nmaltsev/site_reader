
def filter_html(
    html: str,
    preserve_comments: bool = True,
    preserve_cdata: bool = True
) -> str:

    result = []
    length = len(html)
    i = 0

    skip_tags = {"template", "script", "style"}
    strip_tags = {"div", "span"}

    skip_stack = []
    preserve_stack = []

    while i < length:

        if html[i] != '<':
            if not skip_stack:
                result.append(html[i])
            i += 1
            continue

        # Preserve or discard HTML comments.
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

        # Preserve or discard CDATA sections.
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

        # Find the end of the current tag.
        tag_end = html.find('>', i + 1)

        if tag_end == -1:
            if not skip_stack:
                result.append(html[i:])
            break

        content = html[i + 1:tag_end]
        original_tag = html[i:tag_end + 1]

        if content.startswith(('!', '?')):
            if not skip_stack:
                result.append(original_tag)

            i = tag_end + 1
            continue

        # Extract tag properties.
        is_closing = content.startswith('/')
        is_self_closing = content.rstrip().endswith('/')

        normalized = content.strip()

        if is_closing:
            normalized = normalized[1:].lstrip()

        separator = normalized.find(' ')

        if separator == -1:
            tag = normalized.rstrip('/')
            attributes = ''
        else:
            tag = normalized[:separator].rstrip('/')
            attributes = normalized[separator + 1:]

        tag = tag.lower()

        # Handle closing tags.
        if is_closing:

            if skip_stack:
                if tag == skip_stack[-1]:
                    skip_stack.pop()

            elif preserve_stack:
                result.append(original_tag)

                if tag == preserve_stack[-1]:
                    preserve_stack.pop()

            elif tag not in strip_tags:
                result.append(original_tag)

            i = tag_end + 1
            continue

        # Handle self-closing tags.
        if is_self_closing:
            if not skip_stack:
                result.append(original_tag)

            i = tag_end + 1
            continue

        # Inside a preserved contenteditable element.
        if preserve_stack:
            result.append(original_tag)
            preserve_stack.append(tag)

            i = tag_end + 1
            continue

        # Filter template, script and style contents.
        if tag in skip_tags:
            skip_stack.append(tag)

            i = tag_end + 1
            continue

        # Preserve contenteditable elements.
        if 'contenteditable' in attributes.lower():
            result.append(original_tag)
            preserve_stack.append(tag)

            i = tag_end + 1
            continue

        # Remove div/span opening tags.
        if tag in strip_tags:
            i = tag_end + 1
            continue

        result.append(original_tag)
        i = tag_end + 1

    return ''.join(result)
