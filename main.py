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

