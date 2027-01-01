import json,re,sys,shutil,glob,os
sys.path.insert(0,'.'); sys.path.insert(0,'/workspace/banma_shadow/scripts')
from parse_mark import parse_mark
import age4_data as A
B='backup_before/'; OUT='history_out/'; os.makedirs(OUT+'past',exist_ok=True)
REPO='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/'
V=json.load(open(B+'verified_results.json'))['races']
cards={r['race_id']:r for r in json.load(open(B+'racecard_2026-12-20.json'))['races']}
def fmt_time(t):
    t=(t or '').strip()
    return t.replace(':','.') if t else None
sex=lambda s:'セ' if s in ('セン','セ') else s
marks={}
for i in range(1,13):
    rid=f'20261220-R{i:02d}'
    hdr,rows=parse_mark(f'raw/mark_R{i:02d}.html'); ix={h:k for k,h in enumerate(hdr)}
    m={}
    for c in rows:
        n=int(c[ix['馬番']]); fin=c[ix['着順']].strip()
        bw=re.match(r'(\d+)',c[ix['馬体重（増減）']] or '')
        m[n]={'finish':int(fin) if fin.isdigit() else None,'note':c[ix['着差']],'bw':int(bw.group(1)) if bw else None,'time':fmt_time(c[ix['タイム']]),'name':c[ix['馬名']]}
    marks[rid]=m
# ---- results_from_pdf
raw=open(B+'results_from_pdf.json',encoding='utf-8').read()
R=json.loads(raw)
for sep in [(',',':'),(', ',': ')]:
    for tail in ['','\n']:
        if json.dumps(R,ensure_ascii=False,separators=sep)+tail==raw: print('results serialization',sep,repr(tail))
added=[]
for rid in sorted(marks):
    assert rid not in R['races'], rid
    ce={e['umaban']:e for e in cards[rid]['entries']}
    rows=[]
    for n,m in marks[rid].items():
        if m['finish'] is None: print('  skip non-finisher',rid,n,m['name'],m['note']); continue
        e=ce[n]; assert e['name']==m['name'],(rid,n)
        rows.append({'finish':m['finish'],'gate':e['gate'],'umaban':n,'name':e['name'],'sex':sex(e['sex']),'age':e['age'],'sled_weight':e['sled_weight'],'body_weight':m['bw'],'time':m['time']})
    rows.sort(key=lambda h:(h['finish'],h['umaban']))
    for h in rows: assert h['body_weight'] and h['time'],(rid,h)
    R['races'][rid]=rows; added.append(rid)
R['meta']['races']=len(R['races'])
R['meta'].setdefault('history_refresh',[]).append({'added_races':len(added),'range':[added[0],added[-1]],'sources':['NAR RaceMarkTable 2026-12-20 R1〜R12 (着順・馬体重・タイム)','racecard_2026-12-20.json (枠・性齢・積載)','verified_results.json 照合 (全着順一致)']})
json.dump(R,open(OUT+'results_from_pdf.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':')); open(OUT+'results_from_pdf.json','a').write('\n' if raw.endswith('\n') else '')
print('results added',len(added),'total',len(R['races']))
# ---- y_signals_history
yraw=open(B+'y_signals_history.json',encoding='utf-8').read()
Y=json.loads(yraw)
print('y serialization compact:', json.dumps(Y,ensure_ascii=False,separators=(',',':'))==yraw)
rf={r['race_id']:r for r in json.load(open(REPO+'races_from_pdf.json'))}
nadd=0
for rid in sorted(marks):
    assert rid not in Y['races']
    ct,cv=A.parse_class(rf[rid]['name'])
    Y['races'][rid]=[ct,cv]
    ce={e['umaban']:e for e in cards[rid]['entries']}
    ver={f['umaban']:f for f in V[rid]['finishes']}
    starters=[]
    for n,m in marks[rid].items():
        st=ver[n]['status']
        if st in ('finished','dnf','disqualified'): starters.append((n,st,m['finish']))
        else: print('  nonstarter',rid,n,st)
    N=len(starters)
    for n,st,f in starters:
        name=ce[n]['name']
        fin=0 if (st!='finished' or f is None) else int(f)
        Y['starts'].setdefault(name,[]).append([rid,fin,N]); nadd+=1
        if fin==0: Y['n_dnf']+=1; print('  dnf',rid,n,name)
Y['through']='2026-12-20'; Y['n_races']=len(Y['races']); Y['n_starts']+=nadd
Y0=json.loads(yraw)
assert all(Y['races'][k]==v for k,v in Y0['races'].items())
assert all(Y['starts'][k][:len(v)]==v for k,v in Y0['starts'].items())
open(OUT+'y_signals_history.json','w',encoding='utf-8').write(json.dumps(Y,ensure_ascii=False,separators=(',',':')))
print('y races',Y['n_races'],'starts',Y['n_starts'],'(+%d)'%nadd,'dnf',Y['n_dnf'],'through',Y['through'])
# ---- past
for f in glob.glob(B+'past/*.json'): shutil.copy2(f,OUT+'past/')
out=[]
for r in sorted(rf.values(),key=lambda r:r['race_id']):
    if r['race_date']!='2026-12-20': continue
    nm=r.get('name') or ('帯広%dR %s'%(r['race_no'],r.get('race_name') or ''))
    ents=[{'gate':e['gate'],'umaban':e['umaban'],'name':e['name'],'sled_weight':e['sled_weight'],'jockey':e['jockey'],'weight_reduction':e.get('weight_reduction'),'sex':sex(e['sex']),'age':e['age'],'race_id':r['race_id'],'horse_id':f"{r['race_id']}-{e['umaban']:02d}",'recent_form':0.3} for e in r['entries']]
    out.append({'race_id':r['race_id'],'race_date':r['race_date'],'race_no':r['race_no'],'name':nm,'track_moisture':r.get('track_moisture'),'entries':ents})
prev=open(B+'past/races_1793.json',encoding='utf-8').read()
pj=json.loads(prev); print('past indent1:', json.dumps(pj,ensure_ascii=False,indent=1)==prev, json.dumps(pj,ensure_ascii=False,indent=1)+'\n'==prev)
open(OUT+'past/races_1794.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1)+('\n' if prev.endswith('\n') else ''))
print('past', len(out), out[0]['race_date'])
json.dump({rid:{n:m for n,m in ms.items()} for rid,ms in marks.items()},open('marks_1220.json','w'),ensure_ascii=False,indent=1)
