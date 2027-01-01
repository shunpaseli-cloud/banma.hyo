#!/usr/bin/env python3
"""層別ハイブリッドの影記録用BOX作成。
≤3歳 = 本番アプリの保存BOX、≥4歳平場・重賞 = 並行ベース再建 P4_layer_rule の毎日のBOX。
レースは見送らない。入力は読むだけ。出力はこのフォルダ配下（既定 shadow_out/<YYYYMMDD>/）のみで、既存ファイルには書かない。

使い方:
  python3 shadow_rule.py 2027-01-02 [--prod-dir DIR] [--p4 PATH] [--out DIR]
"""
import argparse, hashlib, json, os, sys
from datetime import datetime
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
HYO = '/home/workdir/banma-hyo'
RB = '/home/workdir/banma-v2-rebuild'
P4_LAYERS = ['≥4歳平場', '重賞']
BASE_LAYERS = ['≤3歳']

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()

def norm_box(b):
    xs = [int(x) for x in str(b).replace('−', '-').split('-') if str(x).strip() != '']
    if len(set(xs)) != 3:
        raise ValueError(f'BOXが3頭ではありません: {b}')
    return '-'.join(map(str, sorted(xs)))

def find_prod(date, override):
    ymd = date.replace('-', '')
    cands = [override] if override else [
        f'{HYO}/shadow_records/prod/{date}',
        f'{HYO}/shadow_records/prod/{ymd}',
        f'{HYO}/shadow_records/prod_backfill_20261228_30/days/{ymd}/prod',
        f'{HYO}/shadow_records/_dryrun/prod/{ymd}',
        f'{HYO}/shadow_records/_dryrun/live_test_20270101/prod/{ymd}',
    ]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, 'races.csv')):
            return c
    return None

def find_p4(date, override):
    ymd = date.replace('-', '')
    if override:
        return override if os.path.exists(override) else None
    c = f'{RB}/share_for_lambda/daily_{ymd}/box.csv'
    if os.path.isfile(c):
        return c
    c = f'{RB}/experiments/outputs/forward_predictions_all.csv'
    if os.path.isfile(c):
        d = pd.read_csv(c, encoding='utf-8-sig')
        if (d['date'].astype(str) == date).any():
            return c
    return None

def load_p4(path, date):
    d = pd.read_csv(path, encoding='utf-8-sig')
    if 'box_P4_layer_rule' in d.columns:
        out = d[['rid', 'layer', 'box_P4_layer_rule']].rename(columns={'box_P4_layer_rule': 'p4_box'})
    elif 'box' in d.columns and 'date' in d.columns:
        d = d[d['date'].astype(str) == date]
        out = d.drop_duplicates('rid')[['rid', 'layer', 'box']].rename(columns={'box': 'p4_box'})
    else:
        raise ValueError(f'再建BOXの列が分かりません: {path} {d.columns.tolist()}')
    out = out[out.rid.astype(str).str.startswith(date.replace('-', ''))].copy()
    out['p4_box'] = out.p4_box.map(norm_box)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('date', help='YYYY-MM-DD または YYYYMMDD')
    ap.add_argument('--prod-dir')
    ap.add_argument('--p4')
    ap.add_argument('--out', help='出力の親フォルダ（既定: このフォルダの shadow_out）')
    a = ap.parse_args()
    date = a.date
    if len(date) == 8 and '-' not in date:
        date = f'{date[:4]}-{date[4:6]}-{date[6:]}'
    ymd = date.replace('-', '')

    prod_dir = find_prod(date, a.prod_dir)
    p4_path = find_p4(date, a.p4)
    if prod_dir is None or p4_path is None:
        print(json.dumps(dict(status='missing_input', date=date, prod_dir=prod_dir, p4=p4_path), ensure_ascii=False))
        sys.exit(2)

    parent = os.path.abspath(a.out) if a.out else os.path.join(HERE, 'shadow_out')
    if not parent.startswith(HERE + os.sep) and parent != HERE:
        # フォルダ外は許可しない（shadow_records・本番・gh-pages への書き込み防止）
        print(json.dumps(dict(status='refused_out_outside_folder', out=parent), ensure_ascii=False)); sys.exit(3)
    outdir = os.path.join(parent, ymd)
    if os.path.exists(outdir):
        print(json.dumps(dict(status='exists_not_overwriting', out=outdir), ensure_ascii=False)); sys.exit(4)

    prod = pd.read_csv(os.path.join(prod_dir, 'races.csv'), encoding='utf-8-sig')
    prod = prod.rename(columns={'race_id': 'rid'})
    prod = prod[['rid', 'layer', 'box'] + (['race_name'] if 'race_name' in prod.columns else [])].rename(columns={'box': 'prod_box', 'layer': 'prod_layer'})
    prod['prod_box'] = prod.prod_box.map(norm_box)
    p4 = load_p4(p4_path, date).rename(columns={'layer': 'p4_layer'})
    m = prod.merge(p4, on='rid', how='outer', indicator=True)
    if (m._merge != 'both').any():
        print(json.dumps(dict(status='race_mismatch', rows=m[m._merge != 'both'][['rid', '_merge']].astype(str).to_dict('records')), ensure_ascii=False)); sys.exit(5)
    m['layer_agree'] = m.prod_layer == m.p4_layer
    m['layer'] = m.prod_layer
    m['source'] = m.layer.map(lambda L: 'P4' if L in P4_LAYERS else '本番')
    unknown = sorted(set(m.layer) - set(P4_LAYERS) - set(BASE_LAYERS))
    if unknown:
        print(json.dumps(dict(status='unknown_layer', layers=unknown), ensure_ascii=False)); sys.exit(6)
    m['hybrid_box'] = [p if s == 'P4' else b for p, b, s in zip(m.p4_box, m.prod_box, m.source)]
    m['changed_vs_prod'] = m.hybrid_box != m.prod_box
    m['race_no'] = m.rid.str.extract(r'R(\d+)').astype(int)
    m = m.sort_values('race_no')
    cols = ['rid', 'race_no', 'layer', 'p4_layer', 'layer_agree', 'source', 'prod_box', 'p4_box', 'hybrid_box', 'changed_vs_prod']
    if 'race_name' in m.columns:
        cols.insert(2, 'race_name')
    os.makedirs(outdir)
    m[cols].to_csv(os.path.join(outdir, 'boxes.csv'), index=False, encoding='utf-8-sig')
    meta = dict(kind='layer_hybrid_prod_le3_p4_ge4_graded', date=date,
                created=datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),
                rule={'≤3歳': '本番アプリ保存BOX', '≥4歳平場': '再建 P4_layer_rule', '重賞': '再建 P4_layer_rule'},
                prod_dir=prod_dir, prod_races_sha256=sha(os.path.join(prod_dir, 'races.csv')),
                p4_path=p4_path, p4_sha256=sha(p4_path),
                races=int(len(m)), p4_races=int((m.source == 'P4').sum()), changed_vs_prod=int(m.changed_vs_prod.sum()),
                layer_disagree=int((~m.layer_agree).sum()),
                note='本番側は本番アプリの保存BOXであり、検証基準 H_prev_all3 とは別物。再建側の毎日のBOXは固定候補（2023年1月2日〜2026年12月21日で学習、Split2の選択で全層 NP_blend）。')
    with open(os.path.join(outdir, 'boxes.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, races=m[cols].to_dict('records')), f, ensure_ascii=False, indent=1)
    print(json.dumps(dict(status='ok', out=outdir, **{k: meta[k] for k in ['races', 'p4_races', 'changed_vs_prod', 'layer_disagree', 'prod_dir', 'p4_path']}), ensure_ascii=False))

if __name__ == '__main__':
    main()
