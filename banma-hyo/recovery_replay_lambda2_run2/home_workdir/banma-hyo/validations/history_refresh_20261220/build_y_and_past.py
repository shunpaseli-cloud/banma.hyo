import json,collections,glob,os,shutil
from collections import defaultdict
B='backup_before/'; OUT='history_out/'
REPO='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/'
# ---- y_signals_history: same builder logic as scripts/build_y_signals_history.py, through 2026-12-19
Y0=json.load(open(B+'y_signals_history.json'))
uni=json.load(open('/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work/races_unified_ext.json'))
THROUGH='2026-12-19'
races={}; starts=defaultdict(list); n_starts=n_dnf=0; names=defaultdict(set)
for race in uni:
    if race['date']>THROUGH: continue
    rid=race['rid']; races[rid]=[race.get('ctype'),race.get('cval')]
    st=[h for h in race['horses'] if h.get('starter')]; n=len(st)
    for h in st:
        key=h['key']; name=key.split('|')[0]; names[name].add(key)
        dnf=h.get('status') in ('did_not_finish','disqualified') or h.get('finish') is None
        fin=0 if dnf else int(h['finish'])
        n_dnf+=dnf; starts[name].append([rid,fin,n]); n_starts+=1
coll={n:sorted(k) for n,k in names.items() if len(k)>1}
assert not coll, coll
# existing content must be preserved exactly
assert all(Y0['races'][k]==v for k,v in Y0['races'].items() if k in races) and set(Y0['races'])<=set(races)
for k,v in Y0['starts'].items():
    assert starts[k][:len(v)]==v, k
Y=dict(Y0); Y.update({'through':THROUGH,'n_races':len(races),'n_starts':n_starts,'n_dnf':n_dnf,'races':races,'starts':dict(starts)})
open(OUT+'y_signals_history.json','w',encoding='utf-8').write(json.dumps(Y,ensure_ascii=False,separators=(',',':')))
new=[k for k in races if k not in Y0['races']]
print('y: races',len(races),'(+%d)'%len(new),new[0],new[-1],'starts',n_starts,'dnf',n_dnf,'max',max(races))
print('y new races with ctype None:',[k for k in new if races[k][0] is None])
# ---- past cards
for f in glob.glob(B+'past/*.json'): shutil.copy2(f, OUT+'past/')
bydate=collections.defaultdict(list)
for r in json.load(open(REPO+'races_from_pdf.json')):
    if '2026-11-06'<=r['race_date']<=THROUGH: bydate[r['race_date']].append(r)
for d in ['2026-11-14','2026-12-12']:
    bydate[d]=json.load(open(REPO+f'racecards/racecard_{d}.json'))['races']
sex=lambda s:'セ' if s in ('セン','セ') else s
num=1775; made=[]
for d in sorted(bydate):
    out=[]
    for r in sorted(bydate[d],key=lambda r:r['race_no']):
        nm=r.get('name') or ('帯広%dR %s'%(r['race_no'],r.get('race_name') or ''))
        ents=[]
        for e in r['entries']:
            ents.append({'gate':e['gate'],'umaban':e['umaban'],'name':e['name'],'sled_weight':e['sled_weight'],'jockey':e['jockey'],'weight_reduction':e.get('weight_reduction'),'sex':sex(e['sex']),'age':e['age'],'race_id':r['race_id'],'horse_id':f"{r['race_id']}-{e['umaban']:02d}",'recent_form':0.3})
        out.append({'race_id':r['race_id'],'race_date':r['race_date'],'race_no':r['race_no'],'name':nm,'track_moisture':r.get('track_moisture'),'entries':ents})
    fn=OUT+f'past/races_{num}.json'; num+=1
    open(fn,'w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
    made.append((fn,d,len(out),sum(len(x['entries']) for x in out)))
for m in made: print(m)
