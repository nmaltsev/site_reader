strip_tags = {"div", "span"}
raw_tags = {"script", "style"}

void_tags = {
    "area", "base", "br", "col", "embed", "hr",
    "img", "input", "link", "meta", "param",
    "source", "track", "wbr"
}

class DocType:
    def __init__(self, content):
        pass

class Node:
    def __init__(self, tag, attributes, childrens):
        pass

class Comment:
    def __init__(self, content):
        pass

class Cdata:
    def __init__(self, content):
        pass


def parse_html(html:str) ->
    out = []

    return out
