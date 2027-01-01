#!/usr/bin/env python3
"""再現確認: バックテスト(asis)のBOXと、本番が実際に保存・公開した予想の一致。"""
import json, glob, pathlib
import pandas as pd
V = pathlib.Path('/home/workdir/banma-hyo/validations/prod_app_backtest_20270101'); OUT = V / 'out'
SNAP = pathlib.Path('/home/workdir/banma-hyo/results_20261228_21/repo/frontend/dist/prediction-history/pred-20261228T124716JST-c0962036203c/prediction-snapshot.json')
d = json.loads(SNAP.read_text()); R = d['races']; R = list(R.values()) if isinstance(R, dict) else R
pub = {}
for r in R:
    sm = r.get('selection_meta') or {}
    top = sm.get('top3') or []
    pub[r['race_id']] = dict(pub_box='-'.join(map(str, sorted(int(h['umaban']) for h in top))) if len(top) == 3 else '',
                             pub_model=json.dumps({k: (r.get('model') or {}).get(k) for k in ('kind', 'which', 'asOf')}, ensure_ascii=False) if isinstance(r.get('model'), dict) else str(r.get('model'))[:80],
                             pub_moist=(r.get('moisture') or {}).get('model_selection_pct') if isinstance(r.get('moisture'), dict) else None,
                             pub_moist_src=(r.get('moisture') or {}).get('source') if isinstance(r.get('moisture'), dict) else None,
                             pub_saved=r.get('snapshot_saved_at'), pub_status=r.get('prediction_status'), pub_selector=sm.get('box_source') or sm.get('selector') or sm.get('age4_model') or '')
rows = []
for f in sorted(glob.glob(str(V / 'runs/asis/prod/*/races.csv'))):
    x = pd.read_csv(f)
    for r in x.itertuples():
        if r.race_id in pub:
            p = pub[r.race_id]
            rows.append(dict(race_id=r.race_id, date=r.race_id[:8], layer=r.layer, bt_box=r.box, bt_kind=r.model_kind, bt_which=r.model_which, bt_moist=r.moisture_model_pct, bt_moist_src=r.moisture_source, **p))
df = pd.DataFrame(rows); df['same'] = df.bt_box == df.pub_box
df.to_csv(OUT / 'repro_vs_published_snapshot.csv', index=False)
print('published snapshot compare n=', len(df), 'same=', int(df.same.sum()), f'{df.same.mean()*100:.1f}%')
print(df.groupby('date').same.agg(['size', 'sum']).T.to_string())
print(df.groupby('layer').same.agg(['size', 'sum', 'mean']).to_string())
df['moist_same'] = (pd.to_numeric(df.bt_moist, errors='coerce') - pd.to_numeric(df.pub_moist, errors='coerce')).abs() < 1e-9
print('moisture same:', df.groupby('moist_same').same.agg(['size', 'sum']).to_string())
print(df[['pub_moist_src', 'bt_moist_src']].value_counts().head(8).to_string())
print(df.pub_model.value_counts().head(8).to_string())
# 12月28〜30日 36R: 既存の本番保存（dryrun 保存、公開の元）との一致
rows = []
for dn in ['20261228', '20261229', '20261230']:
    a = V / f'runs/asis/prod/{dn}/races.csv'; b = pathlib.Path(f'/home/workdir/banma-hyo/shadow_records/_dryrun/prod/{dn}/races.csv')
    if a.exists() and b.exists():
        A = pd.read_csv(a).set_index('race_id'); B = pd.read_csv(b).set_index('race_id')
        for rid in B.index:
            rows.append(dict(race_id=rid, bt=A.box.get(rid), saved=B.box[rid], pub=pub.get(rid, {}).get('pub_box'), bt_m=A.moisture_model_pct.get(rid), saved_m=B.moisture_model_pct[rid]))
if rows:
    e = pd.DataFrame(rows); e['same_saved'] = e.bt == e.saved; e['same_pub'] = e.bt == e.pub
    e.to_csv(OUT / 'repro_36R.csv', index=False)
    print('36R: same as saved', int(e.same_saved.sum()), '/', len(e), '; 12/28 same as published', int(e[e.pub.notna() & (e.pub != '')].same_pub.sum()), '/', int((e.pub.notna() & (e.pub != '')).sum()))
    print(e[~e.same_saved].to_string())
