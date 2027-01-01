import json,sys
s=json.load(open('/tmp/lam_snap.json'))
m=s['meta']
w=m['weather']['raw'] if isinstance(m['weather'],dict) and m['weather'].get('raw') else None
print('weather keys', list(m['weather'].keys()) if isinstance(m['weather'],dict) else type(m['weather']))
json.dump(w,open('/workspace/banma-hyo/ops/work/jan02_weather_raw_from_snapshot.json','w'))
json.dump(m['prod_20270102']['moisture_v2_effective'],open('/workspace/banma-hyo/ops/work/jan02_v2map_from_snapshot.json','w'),ensure_ascii=False)
races=json.load(open('/workspace/banma-hyo/ops/work/racecards/pdf_0000001805.json'))
st={r['race_id']:r['scheduled_start_at'] for r in s['races']}
for r in races: r['post_time']=st[r['race_id']][11:16]
json.dump(races,open('/workspace/banma-hyo/ops/work/jan02_races.json','w'),ensure_ascii=False,indent=1)
print(m['weather'].get('retrieved_at'), m['generated_at_asia_tokyo'])
