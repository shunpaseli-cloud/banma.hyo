import json, sys, csv
P=json.load(open('/home/workdir/banma-hyo/ops/comments/packs/20270102/material_pack.json'))
HS={}
for r in csv.DictReader(open('/home/workdir/banma-hyo/ops/h_daily/out_test/20270102/h_horse_scores.csv')): HS[(r['race_id'],int(r['umaban']))]=r.get('h_rank')
A={}
for f in ['/home/workdir/banma-hyo/shadow_records/_dryrun/h_static_0102_v3_inputs/age4flat_scores_20270102_with_R12.csv']:
    for r in csv.DictReader(open(f,encoding='utf-8-sig')): A[(r['レース'],int(r['馬']))]=r['順位']
want=sys.argv[1:]
for r in P['races']:
    if r['race_id'][-3:] not in want: continue
    print('##',r['race_id'][-3:],r['race_name'],r['class'],r['layer'],'頭数',r['field_size'],'BOX表示',r['box_display'],'推奨' if r['recommended'] else '見送り','flags',json.dumps(r['race_flags'],ensure_ascii=False)[:400])
    for h in r['horses']:
        f=h['flags']; k=(r['race_id'],h['umaban'])
        hr=A.get(k) or HS.get(k) or ''
        kg=('最軽量' if f['最軽量'] else '最軽量タイ' if f['最軽量タイ'] else 'トップ' if f['トップハンデ'] else 'トップタイ' if f['トップハンデタイ'] else '')
        p5=' / '.join(f"{p['date_jp']}{p.get('class') or ''} {p['finish'] if p['finish'] else p['status']}着 {p['sled']} {p['jockey'][:3]}" for p in h['past5'][:4])
        print(f"{h['umaban']} {h['name']} {h['sex']}{h['age']} {h['sled_weight']}{kg} {h['jockey']}{'☆' if h['reduction'] else ''} M{h['model_rank']} H{hr} 差{f['前走からの斤量差kg']:+} {'乗替(' + f['前走騎手'] + ')' if f['乗り替わり'] else ''} {f['間隔表記']} | {p5}")
