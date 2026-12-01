import re
import sys

def cleanup_reg(html):
    # Remove <script> and <style> tags and their contents
    return re.sub(
        r'<(script|style)\b[^>]*>.*?</\1\s*>',
        '',
        html,
        flags=re.IGNORECASE | re.DOTALL
    )


def cleanup(html):
    tags = ("script", "style")

    for tag in tags:
        lower_html = html.lower()
        start_tag = f"<{tag}"
        end_tag = f"</{tag}>"

        while True:
            start = lower_html.find(start_tag)
            if start == -1:
                break

            # Find the end of the opening tag
            opening_end = lower_html.find(">", start)
            if opening_end == -1:
                break

            # Find the closing tag
            end = lower_html.find(end_tag, opening_end)
            if end == -1:
                break

            end += len(end_tag)

            # Remove the entire element
            html = html[:start] + html[end:]
            lower_html = html.lower()

    return html

def cleanup_template(html):
    lower_html = html.lower()

    while True:
        start = lower_html.find("<template")
        if start == -1:
            break

        depth = 0
        pos = start

        while pos < len(html):
            next_open = lower_html.find("<template", pos)
            next_close = lower_html.find("</template>", pos)

            if next_close == -1:
                break

            if next_open != -1 and next_open < next_close:
                # Make sure this is an actual opening tag
                tag_end = lower_html.find(">", next_open)
                if tag_end == -1:
                    break

                depth += 1
                pos = tag_end + 1
            else:
                depth -= 1
                pos = next_close + len("</template>")

                if depth == 0:
                    html = html[:start] + html[pos:]
                    lower_html = html.lower()
                    break
        else:
            break

        if depth != 0:
            break

    return html

def page_cleanup(html):
    pass


if __name__ == '__main__':
    print('process: ', sys.argv[1])
