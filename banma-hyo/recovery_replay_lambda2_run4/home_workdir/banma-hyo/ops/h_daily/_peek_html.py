import glob,re
from bs4 import BeautifulSoup
fs=sorted(glob.glob('/tmp/banma_raw_2026-12-30/R05_*.html')); print(len(fs), fs[-1:])
h=open(fs[-1]).read(); s=BeautifulSoup(h,'html.parser'); ts=s.find_all('table'); print(len(ts))
for tr in ts[0].find_all('tr')[:4]: print([c.get_text(' ',strip=True) for c in tr.find_all(['td','th'])])
tx=re.sub(r'\s+',' ',s.get_text(' ')); i=tx.find('競走成績'); print(tx[i-200:i+300])
for tb in ts[1:3]:
  for tr in tb.find_all('tr')[:12]: print([c.get_text(' ',strip=True) for c in tr.find_all(['td','th'])])
