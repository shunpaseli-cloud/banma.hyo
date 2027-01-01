import re
from bs4 import BeautifulSoup
def parse_mark(path):
    s=BeautifulSoup(open(path,encoding='utf-8',errors='replace').read(),'lxml')
    best=None
    for t in s.find_all('table'):
        heads=[th.get_text(' ',strip=True) for th in t.find_all('th')]
        hj=' '.join(heads)
        if '着順' in hj and '馬体重' in hj and '馬番' in hj:
            best=t;break
    if best is None: return None
    rows=[]
    trs=best.find_all('tr')
    # header cells
    hdr=None
    for tr in trs:
        cells=[c.get_text(' ',strip=True) for c in tr.find_all(['th','td'])]
        if hdr is None:
            if any('着順' in c for c in cells) and any('馬番' in c for c in cells): hdr=[re.sub(r'\s','',c) for c in cells]
            continue
        if len(cells)<5: continue
        rows.append(cells)
    return hdr,rows
if __name__=='__main__':
    import sys
    for p in sys.argv[1:]:
        h,r=parse_mark(p); print(p,h); [print('  ',x) for x in r]
