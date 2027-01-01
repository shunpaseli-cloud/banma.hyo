import re,glob
for f in sorted(glob.glob('/tmp/lambda_t172/nar/deba_*.html')):
    t=open(f,encoding='utf-8',errors='ignore').read()
    infos=[re.sub(r'\s+',' ',re.sub(r'<[^>]+>','',m)).strip() for m in re.findall(r'<td class="info"[^>]*>(.*?)</td>',t,re.S)]
    nums=[re.sub(r'\s+','',re.sub(r'<[^>]+>','',m)) for m in re.findall(r'<td rowspan="5" class="horseNum">(.*?)</td>',t,re.S)]
    gates=[re.sub(r'\s+','',re.sub(r'<[^>]+>','',m)) for m in re.findall(r'class="courseNum[^"]*">(.*?)</td>',t,re.S)]
    print(f.split('/')[-1], 'n',len(nums), nums, gates, 'info:', infos)
