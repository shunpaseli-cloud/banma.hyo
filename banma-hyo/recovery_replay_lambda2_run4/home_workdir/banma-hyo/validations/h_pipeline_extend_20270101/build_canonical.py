#!/usr/bin/env python3
# 既存 canonical_races.json（〜2026年11月7日、読み取りのみ）に、公式月次ZIPの2026年11月8日〜12月30日分を
# normalize.py と同じ規則で足した延長版を作る。11月1日〜7日は新旧の一致を検査する。
from pathlib import Path
import json,re,unicodedata,collections,datetime
HERE=Path(__file__).resolve().parent
NOW=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
num=lambda s:float(re.sub(r'^[☆★△▲◇]\s*','',unicodedata.normalize('NFKC',str(s)))) if re.fullmatch(r'[☆★△▲◇]?\s*\d+(?:\.\d+)?',unicodedata.normalize('NFKC',str(s))) else None
def key(r):return r['競走年月日']+f"-R{int(r['レース番号']):02d}"
R={};H=collections.defaultdict(dict);P=collections.defaultdict(list)
for path in [HERE/'official/obihiro_2026_11.json',HERE/'official/obihiro_2026_12.json']:
 d=json.loads(path.read_text())
 for r in d['tables']['racelist']:R[key(r)]=r
 for e in d['tables']['horselist']:H[key(e)][int(e['馬番'])]=e
 for p in d['tables']['payback']:P[key(p)].append(p)
new=[];status=collections.Counter()
for rid,r in sorted(R.items()):
 date=rid[:4]+'-'+rid[4:6]+'-'+rid[6:8];start=date+'T'+r['発走時刻'][:2]+':'+r['発走時刻'][2:]+':00+09:00';future=datetime.datetime.fromisoformat(start)>NOW
 entries=[];statuses=collections.Counter();unknown=[]
 for n,e in sorted(H[rid].items()):
  f=int(e['着順']) if e['着順'].isdigit() else None;st='finished' if f is not None else e['着差'].strip()
  statuses[st]+=1
  if st in ['出走取消','競走除外','競走取止め']:continue
  if st not in ['finished','競走中止','失格']:unknown.append(st);continue
  entries.append(dict(horse_id=rid+f'-{n:02d}',name=e['馬名'],birth_date=e['生年月日'],umaban=n,gate=num(e['枠番']),sex={'セン':'セ'}.get(e['性'],e['性']),age=num(e['齢']),sled_weight=num(e['負担重量']),body_weight=num(e['馬体重']),jockey=e['騎手名'],finish=f,status=st))
 pays={}
 for p in P[rid]:
  c=[num(p[f'３連単組番馬番{i}']) for i in [1,2,3]];a=num(p['３連単払戻金（円）'])
  if all(v is not None for v in c) and a is not None:pays[tuple(map(int,c))]=a
 m=num(r['馬場']);wins=sum(e['finish']==1 for e in entries);tops=sum(e['finish'] is not None and e['finish']<=3 for e in entries)
 canceled=statuses['競走取止め']>0 and not entries and not unknown;valid=not unknown and wins>0 and tops>=3
 reason='future_not_final' if future else 'canceled' if canceled else 'unknown_status_or_no_complete_result' if not valid else 'missing_moisture' if m is None else 'missing_sled_weight_or_gate_or_jockey' if any(e['sled_weight'] is None or e['gate'] is None or not e['jockey'] for e in entries) else 'missing_trifecta_payout' if not pays else 'eligible'
 status[reason]+=1
 rr=dict(race_id=rid,date=date,year=int(rid[:4]),race_no=int(r['レース番号']),name=r['レース名'],post_time=start,moisture=m,distance=num(r['距離']),published_entries=int(r['頭数']),listed_horses=len(H[rid]),actual_starters=len(entries),status=reason,horse_status_counts=dict(statuses),unknown_statuses=unknown,winners=wins,top3=tops,trifecta_payouts=[dict(combo=list(c),yen=int(a)) for c,a in pays.items()],source_url=f'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?k_raceDate={rid[:4]}%2f{rid[4:6]}%2f{rid[6:8]}&k_raceNo={int(r["レース番号"])}&k_babaCode=3')
 if valid and not future and not canceled:new.append(dict(**rr,entries=entries))
old=json.load(open('/workspace/banma_confidence_backtest_2023_2026/canonical_races.json'))
oldby={r['race_id']:r for r in old}
chk=collections.Counter()
for r in new:
 if r['date']<='2026-11-07':
  o=oldby.get(r['race_id'])
  if o is None: chk['missing_in_old']+=1; continue
  a={k:v for k,v in o.items() if k!='source_url'}; b={k:v for k,v in r.items() if k!='source_url'}
  chk['same' if json.dumps(a,sort_keys=True,ensure_ascii=False)==json.dumps(b,sort_keys=True,ensure_ascii=False) else 'diff']+=1
ext=old+[r for r in new if r['date']>='2026-11-08']
ext.sort(key=lambda r:r['race_id'])
(HERE/'canonical_races_ext.json').write_text(json.dumps(ext,ensure_ascii=False,separators=(',',':')))
added=[r for r in new if r['date']>='2026-11-08']
print('status',dict(status));print('nov1-7 check',dict(chk));print('old',len(old),'added',len(added),'days',len({r['date'] for r in added}),'last',max(r['date'] for r in added))
