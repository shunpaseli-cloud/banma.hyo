#!/usr/bin/env python3
"""影(a) ≥4歳平場 H2M＋専用特徴量の減点のみ（拡大型・移動窓の2系統）を毎朝保存する。本番のBOXは変えない（記録だけ）。
入力（読むだけ）: ops/h_daily/out/<YYYYMMDD>/age4flat_scores.csv（ラムダ2の静的H）、同 manifest.json（出走表・前日までの公式結果JSON）、
  validations/h_pipeline_extend_20270101/canonical_races_ext.json、公式11・12月JSON。発走前の情報だけ（当日馬体重・オッズ・人気は使わない）。
水分: age4flat_scores.csv の「水分_前日帯yhat」（検証の prerace_moist＝前日予測と同じ扱い）。
出力（書き込み一回きり）: <out-root>/shadow_age4flat_h2m_minus/<YYYYMMDD>/boxes.csv・horses.csv・manifest.json
usage: age4flat_h2m_minus_shadow.py --date YYYY-MM-DD [--h-dir DIR] [--age4-csv F] [--card F] [--official-json F ...] [--out-root DIR]
"""
import argparse, csv, json, sys, pathlib, datetime, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path('/home/workdir/banma-hyo'); HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'age4flat_h2m_minus'))
import shadow_lib as SL, feats_a4 as FA
E = ROOT / 'validations/h_pipeline_extend_20270101'
JST = datetime.timezone(datetime.timedelta(hours=9))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--h-dir'); ap.add_argument('--age4-csv'); ap.add_argument('--card')
    ap.add_argument('--official-json', nargs='*'); ap.add_argument('--out-root', default=str(ROOT / 'shadow_records'))
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    out = pathlib.Path(a.out_root) / 'shadow_age4flat_h2m_minus' / DN
    if out.exists(): print(json.dumps(dict(status='exists', dir=str(out)), ensure_ascii=False)); return 0
    hd = pathlib.Path(a.h_dir) if a.h_dir else ROOT / 'ops/h_daily/out' / DN
    man = json.load(open(hd / 'manifest.json')) if (hd / 'manifest.json').is_file() else {}
    ap4 = pathlib.Path(a.age4_csv) if a.age4_csv else hd / 'age4flat_scores.csv'
    if not ap4.is_file(): print(json.dumps(dict(status='no_age4_scores', path=str(ap4)), ensure_ascii=False)); return 5
    A = pd.read_csv(ap4, encoding='utf-8-sig'); A = A[A['日付'] == D]
    card = pathlib.Path(a.card) if a.card else pathlib.Path(man.get('card_source', ''))
    C = pd.read_csv(card)
    if 'name' not in C.columns or 'sled_weight' not in C.columns: print(json.dumps(dict(status='card_format_unsupported', card=str(card)), ensure_ascii=False)); return 6
    if 'change_info' in C.columns: C = C[C.change_info.isna() | ~C.change_info.astype(str).str.contains('取消|除外|取止')]
    rcol = 'rid' if 'rid' in C.columns else 'race_id'
    # 履歴 = canonical（〜12月30日）＋ 前日までの公式結果JSON（日次）
    spec = importlib.util.spec_from_file_location('rhd', str(ROOT / 'ops/h_daily/run_h_daily.py')); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
    canon = json.load(open(E / 'canonical_races_ext.json')); last = max(r['date'] for r in canon)
    offs = a.official_json if a.official_json is not None else man.get('official_daily', [])
    dtabs = [json.load(open(f))['tables'] for f in offs]
    added = R.races_from_tables(dtabs, (datetime.date.fromisoformat(last) + datetime.timedelta(days=1)).isoformat(),
                                (datetime.date.fromisoformat(D) - datetime.timedelta(days=1)).isoformat()) if dtabs else []
    mtabs = [json.load(open(E / f'official/obihiro_2026_{m}.json'))['tables'] for m in (11, 12)] + dtabs
    rides = pd.read_csv(ROOT / 'validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig'); lay = rides.groupby('race_id').layer.first().to_dict()
    H = FA.History(canon + added, mtabs, lay)
    out.mkdir(parents=True)
    brow, hrow = [], []
    for rid, g in A.groupby('レース'):
        cg = C[C[rcol] == rid]
        if cg.empty: continue
        sc = {int(u): float(s) for u, s in zip(g['馬'], g['スコア'])}
        ents = [dict(umaban=int(e['umaban']), name=e['name'], age=e.get('age'), sled_weight=e.get('sled_weight')) for _, e in cg.iterrows()]
        moist = float(g['水分_前日帯yhat'].iloc[0]) if pd.notna(g['水分_前日帯yhat'].iloc[0]) else np.nan
        o = SL.race_shadow(H, D, str(cg.race_name.iloc[0]), ents, sc, moist)
        l2 = str(g['BOXの3頭'].iloc[0]); prov = str(g['暫定'].iloc[0]) if '暫定' in g and pd.notna(g['暫定'].iloc[0]) else ''
        bs = lambda b: '-'.join(map(str, b))
        brow.append(dict(date=D, race_id=rid, race_no=int(rid[-2:]), layer='≥4歳平場', moisture_prevday_yhat=moist, static_h_box=l2, base_box_z=bs(o['base_box']),
                         box_exp=bs(o['box_exp']), box_roll=bs(o['box_roll']), changed_exp=int(bs(o['box_exp']) != l2), changed_roll=int(bs(o['box_roll']) != l2), provisional=prov))
        for i, u in enumerate(o['umaban']):
            hrow.append(dict(race_id=rid, umaban=u, name=o['names'][i], static_h_score=sc[u], z=round(o['z'][i], 6),
                             d_h2m_exp=round(o['d_h2m_exp'][i], 6), d_feat_exp=round(o['d_feat_exp'][i], 6), d_h2m_roll=round(o['d_h2m_roll'][i], 6), d_feat_roll=round(o['d_feat_roll'][i], 6),
                             **{f: o['feats'].iloc[i][f] for f in FA.FEATS}))
    for name, rows in [('boxes.csv', brow), ('horses.csv', hrow)]:
        with open(out / name, 'x', newline='', encoding='utf-8') as f:
            if rows: w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    m = dict(kind='shadow_age4flat_h2m_minus', date=D, generated_at=datetime.datetime.now(JST).isoformat(timespec='seconds'), age4_csv=str(ap4), card=str(card),
             official_json=offs, history_added_races=len(added), races=len(brow), frozen=str(HERE / 'age4flat_h2m_minus/frozen_2027.json'),
             note='記録だけ（本番BOXは変えない）。box_exp＝拡大型（2023年〜2026年12月21日で学習）、box_roll＝移動窓（2026年で学習）。発走前の情報だけ。',
             h_manifest_provisional=man.get('provisional'))
    json.dump(m, open(out / 'manifest.json', 'x'), ensure_ascii=False, indent=1)
    print(json.dumps(dict(status='ok', dir=str(out), races=len(brow), changed_exp=sum(r['changed_exp'] for r in brow), changed_roll=sum(r['changed_roll'] for r in brow)), ensure_ascii=False)); return 0
if __name__ == '__main__': sys.exit(main())
