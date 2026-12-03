[lang=]/template/style/script

preserve_tag_stack = [
    ['div', 1], # 0;
    ['div', 2], #1:
]

<div lang> <!-- 0: preserve_tag_stack.push(['div', 1]) -->
    <div> preserve_tag_stack[-1][1]+=1
    </div> preserve_tag_stack[-1][1]-=1

    <div lang> <!-- 1: preserve_tag_stack.push(['div', 1]) -->
        <div> preserve_tag_stack[-1][1]+=1
        </div> preserve_tag_stack[-1][1]-=1
    </div> <is closing div>! -> preserve_tag_stack[-1] exists && preserve_tag_stack[-1][0]=='div' && preserve_tag_stack[-1][1] == 1 -> save in document
</div>
