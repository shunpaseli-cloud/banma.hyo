import sys, json, io, re, unicodedata
sys.path.insert(0, '/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/scripts')
import fetch_pdf_races as F
import pdfplumber
N=F.N
for d, pid in ((19,'1798'),(20,'1799'),(21,'1800')):
    races=[]; date=None
    for n in (1,2):
        data=open(f'raw/pdf/{pid}_run{n}.pdf','rb').read()
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            t=N(pdf.pages[0].extract_text() or '')
        if m:=re.search(r"令和(d+)年(d+)月(d+)日", t):
            date=f"{2018+int(m.group(1))}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        races+=F.parse_pdf(data,date)
    best={}
    for r in races:
        if len(r["entries"])>len(best.get(r["race_no"],{"entries":[]})["entries"]): best[r["race_no"]]=r
    races=sorted(best.values(), key=lambda r:r["race_no"])
    for r in races:
        n=len(r["entries"])
        for e in r["entries"]:
            u,dd=e["umaban"],max(0,n-8)
            e["gate"]=u if u<=8-dd else 8-dd+(u-(8-dd)+1)//2
    out=[]
    for r in races:
        if not r["entries"]: continue
        rid=f"{date.replace('-','')}-R{r['race_no']:02d}"
        es=[dict(e,race_id=rid,horse_id=f"{rid}-{e['umaban']:02d}",recent_form=0.3) for e in r["entries"]]
        out.append({"race_id":rid,"race_date":date,"race_no":r["race_no"],"name":f"帯広{r['race_no']}R {r['name']}".strip(),"track_moisture":None,"entries":es})
    json.dump(out,open(f'cards/pdf_races_{d}.json','w'),ensure_ascii=False,indent=1)
    print(d,date,len(out),[(r['race_no'],len(r['entries']),sum(1 for e in r['entries'] if e['age'] is None)) for r in out])
