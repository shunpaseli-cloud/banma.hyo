import re,glob,collections
c=collections.Counter()
for f in sorted(glob.glob('/tmp/lambda_t172/nar/deba_*.html')):
    t=open(f,encoding='utf-8',errors='ignore').read()
    for b in re.split(r'<tr class="tBorder">',t)[1:]:
        m=re.search(r'<td class="noBorder">\s*<span[^>]*>(.*?)</span>',b,re.S)
        c[m[1].strip()[:2] if m else None]+=1
        if not m or not re.match(r'(牡|牝|セン?)\d',m[1].strip()):
            print(f, repr(b[:300]) if not m else m[1])
print(c)
t=open('/tmp/lambda_t172/nar/deba_2026-12-29_r11.html',encoding='utf-8').read()
i=t.find('競走除外'); print(re.sub(r'\s+',' ',t[i-2500:i+100]))
