import csv, json, glob
O='/home/workdir/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot'
KIT='/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv'
kh=next(csv.reader(open(KIT,encoding='utf-8',newline='')))
kit={r['rid']:r for r in csv.DictReader(open(KIT,encoding='utf-8',newline=''))}
rep={}
for d in ['20270102','20270103','20261107']:
    p=f'{O}/test_{"past_" if d=="20261107" else ""}{d}/races_{d}.csv'
    b=open(p,'rb').read()
    h=next(csv.reader(open(p,encoding='utf-8',newline='')))
    rows=list(csv.DictReader(open(p,encoding='utf-8',newline='')))
    ent=list(csv.DictReader(open(p.replace('races_','entries_'),encoding='utf-8',newline='')))
    filled=[c for c in kh if any(r[c]!='' for r in rows)]
    info={'header_equal':h==kh,'bom':b[:3]==b'\xef\xbb\xbf','crlf':b'\r' in b,'ends_lf':b.endswith(b'\n'),
          'n_races':len(rows),'n_horses':len(ent),'filled_cols':filled,
          'rows':[(r['rid'],r['layer'],r['field'],r['race_no']) for r in rows]}
    # entries checks
    info['entries_missing_fields']=[e['horse_id'] for e in ent if not (e['name'] and e['sex'] and e['age'] and e['sled_weight'] and e['jockey'])]
    info['change_info']=[(e['horse_id'],e['name'],e['change_info']) for e in ent if e['change_info']]
    txt=open(p.replace('races_','entries_'),encoding='utf-8').read()
    info['odds_words_in_entries']=[w for w in ['オッズ','人気','馬体重'] if w in txt]
    if d=='20261107':
        cmp=[]
        for r in rows:
            k=kit[r['rid']]
            cmp.append({'rid':r['rid'],'layer':(r['layer'],k['layer'],r['layer']==k['layer']),'field':(r['field'],k['field'],r['field']==k['field']),
                        'date':r['date']==k['date'],'race_no':r['race_no']==k['race_no']})
        info['kit_compare']=cmp
        info['kit_match_all']=all(c['layer'][2] and c['field'][2] and c['date'] and c['race_no'] for c in cmp)
        # horse-level kit features
        import gzip
        fr={}
        with gzip.open('/workspace/banma_band_winner_profiles/prevday_v2/kit/features.csv.gz','rt',encoding='utf-8') as f:
            for x in csv.DictReader(f):
                if x['date']=='2026-11-07': fr[(x['rid'],int(x['umaban']))]=x
        mm=[]; 
        for e in ent:
            x=fr.get((e['rid'],int(e['umaban'])))
            if not x: mm.append((e['horse_id'],'not in kit features')); continue
            if x['name']!=e['name']: mm.append((e['horse_id'],'name',e['name'],x['name']))
            if float(x['age'])!=float(e['age']): mm.append((e['horse_id'],'age',e['age'],x['age']))
            if x['sled_weight'] and float(x['sled_weight'])!=float(e['sled_weight']): mm.append((e['horse_id'],'sled',e['sled_weight'],x['sled_weight']))
            sx='セン' if x['sex_gelding'] in ('1','1.0') else ('牡' if x['sex_male'] in ('1','1.0') else '牝')
            if sx!=e['sex']: mm.append((e['horse_id'],'sex',e['sex'],sx))
        info['kit_features_horses']=len(fr); info['kit_features_mismatch']=mm
    if d=='20270102':
        LJ={'≤3歳':'Y','≥4歳平場':'O_normal','重賞':'O_graded'}
        pr={r['race_id']:r for r in csv.DictReader(open('/home/workdir/banma-hyo/shadow_records/prod_preview_20270102/prod/20270102/races.csv',encoding='utf-8'))}
        ph={}
        for x in csv.DictReader(open('/home/workdir/banma-hyo/shadow_records/prod_preview_20270102/prod/20270102/horses.csv',encoding='utf-8')):
            ph[(x['race_id'],int(x['umaban']))]=x
        cmp=[]; mm=[]
        for r in rows:
            q=pr.get(r['rid'])
            cmp.append({'rid':r['rid'],'layer':(r['layer'],LJ[q['layer']]),'field':(r['field'],q['field_size']),'name':q['race_name'],'post':q['post_time']})
        for e in ent:
            x=ph.get((e['rid'],int(e['umaban'])))
            if not x: mm.append((e['horse_id'],'missing in prod')); continue
            if x['name']!=e['name']: mm.append((e['horse_id'],'name',e['name'],x['name']))
            if x['age']!=e['age']: mm.append((e['horse_id'],'age',e['age'],x['age']))
            if x['sex']!=e['sex']: mm.append((e['horse_id'],'sex',e['sex'],x['sex']))
            if x['sled_weight']!=e['sled_weight']: mm.append((e['horse_id'],'sled',e['sled_weight'],x['sled_weight']))
            if e['post_time']!=pr[e['rid']]['post_time']: mm.append((e['horse_id'],'post',e['post_time'],pr[e['rid']]['post_time']))
        info['prod_compare']=cmp
        info['prod_race_match_all']=all(c['layer'][0]==c['layer'][1] and c['field'][0]==c['field'][1] for c in cmp)
        info['prod_horses']=len(ph); info['prod_horse_mismatch']=mm
    rep[d]=info
print(json.dumps(rep,ensure_ascii=False,indent=1))
