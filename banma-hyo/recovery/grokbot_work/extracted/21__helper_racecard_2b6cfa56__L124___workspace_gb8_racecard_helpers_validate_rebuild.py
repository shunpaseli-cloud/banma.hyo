import csv, json, gzip
O='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot'
KIT='/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv'
kh=next(csv.reader(open(KIT,encoding='utf-8',newline='')))
kit={r['rid']:r for r in csv.DictReader(open(KIT,encoding='utf-8',newline=''))}
rep={'_rebuild': {'note': '1月1日 21:30頃の共有コンピュータ再作成で /home/workdir が消えたため /workspace に再作成。旧出力ファイルは残っていないので、前回出力とのバイト比較はできない。',
  'kit_columns': kh, 'kit_n_columns': len(kh),
  'not_repeated': ['1月2日と本番保存 shadow_records/prod_preview_20270102（/home/workdir、消失）との照合',
                   '保存済みNAR出馬表 /tmp/lambda_t172/nar（12月28〜30日・1月2日、48レース463頭）と本番PDF出走表・本番races.csvとの照合（/tmp 消失）',
                   '保護モデル sha256 の旧記録（/home/workdir の全コピー1158件）との比較。/workspace の learned_model*.json 187件で作業前後を比較した']}}
for d in ['20270103','20270102','20261107']:
    sub = 'test_past_20261107' if d=='20261107' else 'test_'+d
    p=f'{O}/{sub}/races_{d}.csv'
    b=open(p,'rb').read()
    h=next(csv.reader(open(p,encoding='utf-8',newline='')))
    rows=list(csv.DictReader(open(p,encoding='utf-8',newline='')))
    ent=list(csv.DictReader(open(p.replace('races_','entries_'),encoding='utf-8',newline='')))
    meta=json.load(open(p.replace('races_','meta_').replace('.csv','.json'),encoding='utf-8'))
    info={'header_equal':h==kh,'bom':b[:3]==b'\xef\xbb\xbf','crlf':b'\r' in b,'ends_lf':b.endswith(b'\n'),
          'n_races':len(rows),'n_horses':len(ent),'filled_cols':[c for c in kh if any(r[c]!='' for r in rows)],
          'rows':[(r['rid'],r['layer'],r['field'],r['race_no']) for r in rows],
          'horses_per_race':meta['horses_per_race'],'race_names':meta['race_names'],
          'entries_missing_fields':[e['horse_id'] for e in ent if not (e['name'] and e['sex'] and e['age'] and e['sled_weight'] and e['jockey'])],
          'change_info':[(e['horse_id'],e['name'],e['change_info']) for e in ent if e['change_info']]}
    if d=='20261107':
        cmp=[]
        for r in rows:
            k=kit[r['rid']]
            cmp.append({'rid':r['rid'],'layer':[r['layer'],k['layer']],'field':[r['field'],k['field']],
                        'date':r['date']==k['date'],'race_no':r['race_no']==k['race_no']})
        info['kit_compare']=cmp
        info['kit_match_all']=all(c['layer'][0]==c['layer'][1] and c['field'][0]==c['field'][1] and c['date'] and c['race_no'] for c in cmp)
        fr={}
        with gzip.open('/workspace/banma_band_winner_profiles/prevday_v2/kit/features.csv.gz','rt',encoding='utf-8') as f:
            for x in csv.DictReader(f):
                if x['date']=='2026-11-07': fr[(x['rid'],int(x['umaban']))]=x
        mm=[]
        for e in ent:
            x=fr.get((e['rid'],int(e['umaban'])))
            if not x: mm.append((e['horse_id'],'not in kit features')); continue
            if x['name']!=e['name']: mm.append((e['horse_id'],'name',e['name'],x['name']))
            if float(x['age'])!=float(e['age']): mm.append((e['horse_id'],'age',e['age'],x['age']))
            if x['sled_weight'] and float(x['sled_weight'])!=float(e['sled_weight']): mm.append((e['horse_id'],'sled',e['sled_weight'],x['sled_weight']))
            sx='セン' if x['sex_gelding'] in ('1','1.0') else ('牡' if x['sex_male'] in ('1','1.0') else '牝')
            if sx!=e['sex']: mm.append((e['horse_id'],'sex',e['sex'],sx))
        info['kit_features_horses']=len(fr); info['kit_features_mismatch']=mm
    rep[d]=info
print(json.dumps(rep,ensure_ascii=False,indent=1))
