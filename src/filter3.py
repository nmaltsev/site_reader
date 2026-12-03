strip_tags = {"div", "span"}
preseve_attributes = ('lang=')
raw_tags = {"script", "style", "template"}

void_tags = {
    "area", "base", "br", "col", "embed", "hr",
    "img", "input", "link", "meta", "param",
    "source", "track", "wbr"
}
TAG_LETTERS = '_-qwertyuiopasdfghjklzxcvbnm'

def filter_html(
    html: str,
    preserve_comments: bool = True,
    preserve_cdata: bool = True,
    debug=True
) -> str:
    length = len(html)
    result = ''
    pos = 0
    next_pos = pos
    level = 0
    
    preserve_tag_stack = [] # lang=
    skip_tag_stack = [] # script/style/template

    while True:
        next_pos = html.find('<', pos)

        if next_pos > -1:
            # TODO 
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
                    if preserve_cdata:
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
                    if preserve_comments:
                        result += comment_fragment
                    pos = end_pos + 3
            elif (html[next_pos+1] in '/' + TAG_LETTERS and html[next_pos+2] in '0123456789/>' + TAG_LETTERS):
                # validate the tag by the 2 leading characters: a/ or /a or aa or a0
                
                end_pos = html.find('>', next_pos)

                if end_pos < 0:
                    # end of document, tag was not closed
                    result += '<' + html[next_pos+1:]
                    pos = length
                    break
                else:
                    raw_tag = html[next_pos+1:end_pos]
                    raw_tag_l = raw_tag.lower()

                    if debug: print(f"[{raw_tag}]")

                    # TODO process tag filtration
                    # TODO ignore nesting  template/script/style
                    # TODO preserve tags with `lang=`
                    if raw_tag[0] != '/':
                        if raw_tag[-1] == '/':
                            raw_tag_l = raw_tag_l[0:-1]
                        tag, attributes = raw_tag_l.split(' ', 1) if ' ' in raw_tag_l else (raw_tag_l, None)
                        print(f"{tag=} {attributes=}")
                        if (tag in raw_tags):
                            if (len(skip_tag_stack) > 0):
                                last = skip_tag_stack[-1]
                                if last[0] == tag:
                                    last[1] += 1
                            else:
                                skip_tag_stack.add([tag, 1])
                        elif (tag in strip_tags):
                            pass 
                        else:
                            pass
                            result += '<' + raw_tag + '>'
                        # result += '<' + raw_tag + '>'
                    else:
                        # a closing tag
                        tag = raw_tag_l[1:]
                        
                        if (tag in raw_tags):
                            if (len(skip_tag_stack) > 0):
                                last = skip_tag_stack[-1]
                                if last[0] == tag:
                                    last[1] -= 1
                            else:
                                skip_tag_stack.add([tag, 1])
                        elif (tag in strip_tags):
                            pass 
                        else:
                            result += '<' + raw_tag + '>'
                        result += '<' + raw_tag + '>'                        
                    pos = end_pos + 1
            else:
                result += html[next_pos]
                pos = next_pos + 1
        else:
            break

    result += html[pos:length]
    return result
