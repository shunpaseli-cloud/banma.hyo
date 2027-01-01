from bs4 import BeautifulSoup
import re, json, unicodedata
C={c:i for i,c in enumerate('①②③④⑤⑥⑦⑧⑨⑩',1)}
def yen(s): return int(s.replace(',','').replace('円',''))
mark={}
for r in range(1,13):
    s=BeautifulSoup(open(f'raw/mark_R{r:02d}.html','rb').read(),'lxml')
    tb=s.find_all('table')
    fin=[];other=[]
    for tr in tb[0].find_all('tr')[1:]:
        c=[x.get_text(' ',strip=True) for x in tr.find_all('td')]
        if len(c)<4: continue
        if c[0].isdigit(): fin.append((int(c[0]),int(c[2]),c[3],c[11] if len(c)>11 else ''))
        else: other.append((c[0],int(c[2]),c[3]))
    pays=[]
    for t in tb[1:]:
        for tr in t.find_all('tr'):
            row=[x.get_text(' ',strip=True) for x in tr.find_all(['td','th'])]
            if row and row[0]=='三連単': pays.append(([int(x) for x in re.findall(r'\d+',row[1])], yen(row[2])))
    mark[r]=dict(fin=sorted(fin),other=other,tri=pays)
t=BeautifulSoup(open('raw/refund.html','rb').read(),'lxml').get_text('\n',strip=True).split('\n')
ref={}; cur=None
for i,l in enumerate(t):
    if re.fullmatch(r'\d+R',l): cur=int(l[:-1]); ref.setdefault(cur,{'tri':[]}); continue
    if cur is not None and l=='三連単':
        j=i+1
        while j<len(t) and re.fullmatch(r'\d+-\d+-\d+',t[j]):
            ref[cur]['tri'].append(([int(x) for x in t[j].split('-')], yen(t[j+1]))); j+=3
sn={}
for r in range(1,13):
    s=BeautifulSoup(open(f'raw/sn_R{r:02d}.html',encoding='utf-8',errors='replace').read(),'lxml')
    tt=s.get_text('\n',strip=True).split('\n')
    tri=[]
    for i,l in enumerate(tt):
        if l=='3連単':
            j=i+1
            while j<len(tt) and re.fullmatch(r'\d+→\d+→\d+',tt[j]):
                tri.append(([int(x) for x in tt[j].split('→')], yen(tt[j+1]))); j+=3
    # finishes from result table rows
    fin=[]
    for tr in s.select('table tr'):
        c=[x.get_text(' ',strip=True) for x in tr.find_all(['td','th'])]
        if len(c)>=4 and (c[0].isdigit() or c[0] in ('競走中止','中止','取消','出走取消','競走除外','除外','失格')) and c[2].isdigit():
            fin.append((int(c[0]) if c[0].isdigit() else c[0], int(c[2]), c[3]))
    sn[r]=dict(fin=fin,tri=tri)
pdfn=unicodedata.normalize('NFKC',open('raw/pdf_res.txt').read())
pdftri=[]
for m in re.finditer(r'三連単\s+([①-⑩])－([①-⑩])－([①-⑩])\s+([\d,]+)円', pdfn):
    pdftri.append(([C[m.group(1)],C[m.group(2)],C[m.group(3)]], yen(m.group(4))))
print('pdf trifecta entries', len(pdftri))
out={}
for r in range(1,13):
    m=mark[r]
    agree_ref = ref.get(r,{}).get('tri')==m['tri']
    agree_sn = sn[r]['tri']==m['tri']
    in_pdf = all(p in pdftri for p in m['tri'])
    sn_top=[f[1] for f in sn[r]['fin'] if isinstance(f[0],int)][:3]
    nar_top=[f[1] for f in m['fin'][:3]]
    print(r, 'NAR', [(f[0],f[1],f[2],f[3]) for f in m['fin'][:3]], 'other', m['other'], 'tri', m['tri'], '| refund', ref.get(r,{}).get('tri'), agree_ref, '| sn', sn[r]['tri'], sn_top, agree_sn, nar_top==sn_top, '| pdf', in_pdf)
    out[r]=dict(nar=m, refund=ref.get(r), sn=sn[r], agree_refund=agree_ref, agree_sn=agree_sn, in_pdf=in_pdf, top3_agree_sn=nar_top==sn_top)
json.dump(dict(races=out,pdf_tri=pdftri),open('crosscheck_raw.json','w'),ensure_ascii=False,indent=1)
