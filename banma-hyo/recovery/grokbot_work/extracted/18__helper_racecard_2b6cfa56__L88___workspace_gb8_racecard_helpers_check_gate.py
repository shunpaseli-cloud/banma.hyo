import json, importlib.util, glob
spec = importlib.util.spec_from_file_location('f', '/workspace/gb8_racecard/fetch_racecard_kit.py'); f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)
bad=0; tot=0
for p in sorted(glob.glob('/tmp/lambda_t172/nar/deba_*.html')):
    fn=p.split('/')[-1]; date=fn[5:15]; no=int(fn[17:19])
    r=f.parse_deba(open(p,encoding='utf-8').read(),date,no)
    c=json.load(open(f'/home/workdir/banma-hyo/ops/cache/pdf/racecard_{date.replace("-","")}.json'))
    cd=[x for x in c['races'] if x['race_no']==no][0]
    cn={e['umaban']:e for e in cd['entries']}
    for x in r['horses']:
        tot+=1
        e=cn[x['umaban']]
        if e['gate']!=x['gate'] or e['name']!=x['name'] or e['sled_weight']!=x['sled_weight']:
            bad+=1; print(fn,x,e['gate'],e['name'],e['sled_weight'])
print('horses',tot,'gate/name/sled mismatches',bad)
