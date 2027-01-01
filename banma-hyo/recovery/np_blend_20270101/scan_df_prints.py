
import os, re, collections, json
roots=['/workspace/banma-hyo/recovery','/workspace/banma-hyo/t211_transcript.txt','/workspace/banma-v2-rebuild/_transcripts','/workspace/banma-v2-rebuild/_recover_work','/workspace/banma-hyo/validations/_recovery_lambda2_work']
files=[]
for root in roots:
    if os.path.isfile(root): files.append(root); continue
    for dp,dn,fn in os.walk(root):
        if 'np_blend_20270101' in dp: continue
        for f in fn: files.append(os.path.join(dp,f))
# DataFrame prints: lines starting with integer index then rid
pat_df = re.compile(r'^\s*(\d+)\s+(20\d{6}-R\d\d)\s+(.*)$')
blocks=collections.Counter()
examples=collections.defaultdict(list)
csv_rows=collections.defaultdict(set)
for p in files:
    try: t=open(p,encoding='utf-8',errors='replace').read()
    except: continue
    t=t.replace('\\n','\n').replace('\\"','"')
    lines=t.split('\n')
    i=0
    while i < len(lines):
        l=lines[i]
        if pat_df.match(l):
            j=i
            while j < len(lines) and (pat_df.match(lines[j]) or lines[j].strip()=='' ):
                j+=1
            n=sum(1 for k in range(i,j) if pat_df.match(lines[k]))
            if n>=3:
                # header is previous non-empty line
                h=i-1
                while h>=0 and lines[h].strip()=='' : h-=1
                hdr=lines[h].strip()[:200] if h>=0 else ''
                blocks[hdr]+=1
                if len(examples[hdr])<3: examples[hdr].append((p, n, i))
            i=j
        else:
            i+=1
for h,c in blocks.most_common(80):
    ex=examples[h]
    print(c, '|', h, '|', [(os.path.basename(a),n) for a,n,_ in ex])
