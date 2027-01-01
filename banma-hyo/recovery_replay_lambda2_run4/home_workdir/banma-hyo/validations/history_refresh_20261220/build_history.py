import json,csv,collections,re,glob,os
from parse_mark import parse_mark
B='backup_before/'
D='/home/workdir/banma-hyo/data/banei_dataset_2023_20261214/'
REPO='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/'
OUT='history_out/'
os.makedirs(OUT+'past',exist_ok=True)
THRU='20261219'
lab=collections.defaultdict(dict)
for r in csv.DictReader(open(D+'labels_results_horse.csv',encoding='utf-8-sig')): lab[r['rid']][int(r['horse_no'])]=r
en=collections.defaultdict(dict)
for r in csv.DictReader(open(D+'entries_pre.csv',encoding='utf-8-sig')): en[r['rid']][int(r['horse_no'])]=r
bw=collections.defaultdict(dict)
for r in csv.DictReader(open(D+'entries_raceday_bodyweight.csv',encoding='utf-8-sig')): bw[r['rid']][int(r['horse_no'])]=r
def fmt_time(t):
    t=(t or '').strip()
    if not t: return None
    if ':' in t: return t.replace(':','.')
    if '.' in t: return t
    t=t.zfill(4); return f"{int(t[:-3])}.{t[-3:-1]}.{t[-1]}"
def mark_rows(path):
    hdr,rows=parse_mark(path)
    ix={h:i for i,h in enumerate(hdr)}
    out={}
    for c in rows:
        n=int(c[ix['馬番']]); fin=c[ix['着順']].strip()
        m=re.match(r'(\d+)',c[ix['馬体重（増減）']] or '')
        out[n]={'finish':int(fin) if fin.isdigit() else None,'gate':int(c[ix['枠']]),'name':c[ix['馬名']],'bw':int(m.group(1)) if m else None,'time':fmt_time(c[ix['タイム']]),'sex_age':c[ix['性齢']],'sled':c[ix['積載重量']]}
    return out
mark14={}
for p in sorted(glob.glob(D+'raw/nar/racemark_2026-12-14_r*.html')):
    rn=int(re.search(r'_r(\d+)',p).group(1)); mark14[f'20261214-R{rn:02d}']=mark_rows(p)
mark19={}
for p in sorted(glob.glob('/home/workdir/banma-hyo/validations/predictions_20261219_21/results/raw/mark_R*.html')):
    rn=int(re.search(r'_R(\d+)',p).group(1)); mark19[f'20261219-R{rn:02d}']=mark_rows(p)
sex=lambda s: 'セ' if s in ('セン','セ') else s
R=json.load(open(B+'results_from_pdf.json'))
added=[]; issues=[]
target=[]
for rid in sorted(set(lab)|set(mark19)):
    if '20261101'<=rid[:8]<=THRU and rid not in R['races']: target.append(rid)
for rid in target:
    rows=[]
    if rid in mark19:
        card={r['race_id']:r for r in json.load(open(REPO+'racecards/racecard_2026-12-19.json'))['races']}[rid]
        ce={e['umaban']:e for e in card['entries']}
        for n,m in mark19[rid].items():
            if m['finish'] is None: continue
            e=ce.get(n)
            if not e: issues.append((rid,n,'no card entry')); continue
            if e['name']!=m['name']: issues.append((rid,n,'name mismatch',e['name'],m['name']))
            rows.append({'finish':m['finish'],'gate':e['gate'],'umaban':n,'name':e['name'],'sex':sex(e['sex']),'age':e['age'],'sled_weight':e['sled_weight'],'body_weight':m['bw'],'time':m['time']})
    else:
        for n,L in lab[rid].items():
            if L['label_status']!='finished' or not L['label_finish']: continue
            E=en[rid][n]; B_=bw[rid].get(n,{}).get('raceday_body_weight_kg','')
            b=int(float(B_)) if B_.strip() else None
            t=fmt_time(L['label_finish_time_raw'])
            if rid in mark14:
                m=mark14[rid].get(n)
                if m:
                    if b is None: b=m['bw']
                    if m['finish']!=int(L['label_finish']): issues.append((rid,n,'finish mismatch mark',m['finish'],L['label_finish']))
                    if m['name']!=E['name']: issues.append((rid,n,'name mismatch',m['name'],E['name']))
            rows.append({'finish':int(L['label_finish']),'gate':int(E['gate']),'umaban':n,'name':E['name'],'sex':sex(E['sex']),'age':int(E['age']),'sled_weight':int(float(E['sled_weight_kg'])),'body_weight':b,'time':t})
    rows.sort(key=lambda h:(h['finish'],h['umaban']))
    for h in rows:
        if h['body_weight'] is None: issues.append((rid,h['umaban'],'bw missing'))
        if h['time'] is None: issues.append((rid,h['umaban'],'time missing'))
    R['races'][rid]=rows; added.append(rid)
R['meta']['races']=len(R['races'])
R['meta'].setdefault('history_refresh',[]).append({'refreshed_at_asia_tokyo':None,'added_races':len(added),'range':[added[0],added[-1]],'sources':['banei_dataset_2023_20261214 (NAR公式月次CSV/entries, 当日馬体重, 結果) 2026-11-01 R11〜2026-12-13','NAR RaceMarkTable 2026-12-14 / 2026-12-19','verified_results.json 照合']})
json.dump(R,open(OUT+'results_from_pdf.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':')); open(OUT+'results_from_pdf.json','a').write('\n')
print('results added',len(added),added[0],added[-1],'total',len(R['races']))
print('issues',issues)
print(collections.Counter(r[:8] for r in added))
