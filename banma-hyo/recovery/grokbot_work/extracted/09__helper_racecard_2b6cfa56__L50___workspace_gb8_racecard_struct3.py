import re,sys,glob
h=open(sys.argv[1],encoding='utf-8',errors='ignore').read()
blocks=re.split(r'<tr class="tBorder">',h)[1:]
b=blocks[0]
i=b.find('<span >牡3')
print(re.sub(r'\n\s*\n','\n',b[i-200:i+5000]))
for f in sorted(glob.glob('/tmp/lambda_t172/nar/deba_*.html')):
    t=open(f,encoding='utf-8',errors='ignore').read()
    flags=[k for k in ['取消','除外','変更情報','競走除外','出走取消'] if k in t]
    print(f.split('/')[-1], len(re.split(r'<tr class="tBorder">',t))-1, flags, 'odds_weight nonempty:', sum(1 for m in re.finditer(r'<td class="odds_weight"[^>]*>(.*?)</td>',t,re.S) if re.sub(r'<[^>]+>','',m[1]).strip()))
