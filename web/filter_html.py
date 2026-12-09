from typing import Optional

STRIP_TAGS = {"div", "span", "link"}
PRESERVE_ATTRIBUTES = ('lang=','rel="icon"', 'rel="alternate"')
RAW_TAGS = {"script", "style", "template", "svg"}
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
                                    if tag not in VOID_TAGS: 
                                        preserve_tag_stack.append([tag, 1])
                                    # preserve_tag_stack.append([tag, 1])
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
