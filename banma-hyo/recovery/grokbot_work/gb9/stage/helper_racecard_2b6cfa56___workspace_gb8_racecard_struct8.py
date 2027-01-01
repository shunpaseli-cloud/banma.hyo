import re
t=open('/tmp/lambda_t172/nar/deba_2026-12-29_r11.html',encoding='utf-8').read()
for b in re.split(r'<tr class="tBorder">',t)[1:]:
    nm=re.search(r'class="horseName"[^>]*>(.*?)</a>',b,re.S)
    spans=re.findall(r'<td class="noBorder">\s*<span[^>]*>(.*?)</span>',b,re.S)
    num=re.search(r'class="horseNum">(.*?)</td>',b,re.S)
    print(num[1].strip() if num else None, nm[1].strip() if nm else None, spans, '競走除外' in b, '取消' in b)
