import re,glob
for f in sorted(glob.glob('/tmp/lambda_t172/nar/deba_*.html')):
  t=open(f,encoding='utf-8',errors='ignore').read()
  for b in re.split(r'<tr class="tBorder">',t)[1:]:
    m=re.search(r'<td class="noBorder">\s*<span[^>]*>(.*?)</span>',b,re.S)
    if m and m[1].strip().startswith('セ'):
        i=b.find('競走除外')
        nm=re.search(r'class="horseName"[^>]*>(.*?)</a>',b,re.S)
        print(f.split('/')[-1], nm[1] if nm else None, repr(m[1]), 'excluded' if i>=0 else '')
        if i>=0: print(re.sub(r'\s+',' ',b[i-200:i+60]))
