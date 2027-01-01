#!/usr/bin/env python3
"""雨帯合議の近似版の検証（1月2日）。読み取りのみ。出力はこのフォルダ内の新規ファイルだけ。"""
import csv, json, hashlib, itertools, os
from pathlib import Path

OUT = Path('/workspace/banma-hyo/validations/consensus_approx_20270101')
REPO = Path('/workspace/banma-hyo-recover-main/frontend/public')
CUR = REPO / 'prediction-snapshot.json'                                   # 公開版（合議後）pred-20270101T194536JST-65f585763a18
PREV = REPO / 'prediction-history/pred-20270101T185529JST-7c23736c6416/prediction-snapshot.json'  # 合議前（公開v1）
SHARE = Path('/workspace/banma-v2-rebuild/share_for_lambda/daily_20270102')
FWD_SRC = '/workspace/banma-hyo/recovery/transcripts/v2_rebuild/01MB8NYHE3P2F09NBZ20VMA4E0.txt'

PUB = {1:'9-6-7',2:'4-9-2',3:'9-4-8',4:'1-3-10',5:'9-2-5',6:'3-9-2',7:'6-1-8',8:'5-3-4',9:'4-8-6',10:'1-5-8',11:'2-4-10',12:'1-3-8'}

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def uma(h): return int(h['horse_id'].split('-')[-1])
def S(xs): return frozenset(int(x) for x in xs)
def fmt(s): return '-'.join(map(str, sorted(s)))

def wcsv(name, rows):
    p = OUT / name
    with open(p, 'x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

inputs = {str(p): sha(p) for p in [CUR, PREV, SHARE/'box.csv', SHARE/'box_rebuilt.csv', SHARE/'horse_scores_rebuilt.csv', SHARE/'README.md', SHARE/'README.md.recovered', Path(FWD_SRC)]}

cur = json.loads(CUR.read_text()); prev = json.loads(PREV.read_text())
assert cur['meta']['version'] == 'pred-20270101T194536JST-65f585763a18'
assert prev['meta']['version'] == 'pred-20270101T185529JST-7c23736c6416'
C = {r['race_no']: r for r in cur['races'] if r['race_date'] == '2027-01-02'}
P = {r['race_no']: r for r in prev['races'] if r['race_date'] == '2027-01-02'}

# 元の再建 上位3頭（順位つき）: forward_pred_20270102.csv の記録（会話記録に残っていた head -40 の出力）
fwd = {}
t = Path(FWD_SRC).read_text(encoding='utf-8')
i = t.find('rid,date,layer,rank,umaban,horse,jockey,score,box')
seg = t[i:i+6000].replace('\\n', '\n')
for line in seg.split('\n')[1:]:
    if not line.startswith('20270102-R'): break
    rid, date, layer, rank, um, name, jk, score, box = line.split(',')
    fwd.setdefault(int(rid[-2:]), []).append((int(rank), int(um), float(score), box))
assert len(fwd) == 12 and all(len(v) == 3 for v in fwd.values()), {k: len(v) for k, v in fwd.items()}

boxcsv = {int(r['rid'][-2:]): r for r in csv.DictReader(open(SHARE/'box.csv', encoding='utf-8-sig'))}
boxreb = {int(r['rid'][-2:]): r for r in csv.DictReader(open(SHARE/'box_rebuilt.csv', encoding='utf-8-sig'))}
reb = {}
for r in csv.DictReader(open(SHARE/'horse_scores_rebuilt.csv', encoding='utf-8-sig')):
    reb.setdefault(int(r['rid'][-2:]), []).append(r)

def base_rank(order, horses_pred):
    """consensus_rain_apply.base_rank と同じ: BOX（box_rank_order順）1〜3位、残りを pred_rank 昇順・同順は馬番昇順。"""
    rest = sorted([u for u in horses_pred if u not in order], key=lambda u: (horses_pred[u], u))
    seq = list(order) + rest
    return {u: i + 1 for i, u in enumerate(seq)}

def share_rank_scores(rows, col):
    s = sorted(rows, key=lambda q: (-float(q[col]), int(q['umaban'])))
    return {int(q['umaban']): i + 1 for i, q in enumerate(s)}

def borda_order(rb, rp):
    return sorted(rb, key=lambda u: (rb[u] + rp[u], rb[u], u))

races = {}
checks = []
for n in range(1, 13):
    c, p = C[n], P[n]
    cr = c['selection_meta'].get('consensus_rain') or {}
    pub = S(c['tickets'][0]); assert pub == S(PUB[n].split('-')), (n, c['tickets'][0])
    order = cr.get('prod_app_box_order')
    prevbox = [int(x) for x in p['tickets'][0]]
    assert order == prevbox, (n, order, prevbox)
    hp_prev = {uma(h): h['pred_rank'] for h in p['predictions']}
    hp_cur = {uma(h): h['pred_rank'] for h in c['predictions']}
    assert hp_prev == hp_cur, n   # 合議はスコア・pred_rank を変えていない
    rb = base_rank(order, hp_prev)
    layer = cr.get('layer')
    races[n] = dict(n=n, rid=c['race_id'], layer=layer, pub=pub, pub_order=c['tickets'][0], prod_box=S(prevbox), prod_order=prevbox,
                    rb=rb, horses=sorted(hp_prev), moisture=cr.get('moisture_pct'), src=cr.get('box_source'),
                    fwd=[u for _, u, _, _ in sorted(fwd[n])], fwd_scores=[s for _, _, s, _ in sorted(fwd[n])],
                    boxcsv=boxcsv[n]['box_P4_layer_rule'], boxreb=boxreb[n]['box_P4_layer_rule'])
    # forward_pred の上位3頭の組 = box.csv の組 か
    checks.append((n, fmt(S(races[n]['fwd'])), races[n]['boxcsv'], fmt(S(races[n]['fwd'])) == races[n]['boxcsv']))

# ---- 再建順位の近似 ----
def rp_from_top3(top3, horses, rb, rest_mode, tie_shift=0):
    rp = {u: i + 1 for i, u in enumerate(top3)}
    rest = [u for u in horses if u not in top3]
    if rest_mode == 'prod':
        rest = sorted(rest, key=lambda u: (rb[u], u))
        for i, u in enumerate(rest): rp[u] = 4 + i
    elif rest_mode == 'umaban':
        for i, u in enumerate(sorted(rest)): rp[u] = 4 + i
    elif rest_mode == 'tied':
        for u in rest: rp[u] = 4 + tie_shift
    return rp

variants = {}   # name -> {race: rp}
variants['1_rebuilt_NP_blend'] = {n: share_rank_scores(reb[n], 'score_NP_blend') for n in races}
variants['1b_rebuilt_rank列'] = {n: {int(q['umaban']): int(q['rank_NP_blend']) for q in reb[n]} for n in races}
for label, top3f in [('rank順', lambda R: R['fwd']), ('box.csv記載順(馬番順)', lambda R: [int(x) for x in R['boxcsv'].split('-')])]:
    for rest_mode, rl in [('prod', '残りは本番順位順'), ('tied', '残りは同順位4位'), ('umaban', '残りは馬番順')]:
        variants[f'2_{label}_{rl}'] = {n: rp_from_top3(top3f(R), R['horses'], R['rb'], rest_mode) for n, R in races.items()}
# 追加: 元の上位3頭を順不同（3頭とも同じ順位2位）にし、残りは本番順位順
def rp_top3_unordered(R):
    rp = {u: 2 for u in R['fwd']}
    rest = sorted([u for u in R['horses'] if u not in R['fwd']], key=lambda u: (R['rb'][u], u))
    for i, u in enumerate(rest): rp[u] = 4 + i
    return rp
variants['2_上位3頭を順不同_残りは本番順位順'] = {n: rp_top3_unordered(R) for n, R in races.items()}
variants['3_本番アプリのみ'] = None

NONGR = [n for n in range(1, 13) if n != 8]
results = {}
for name, rpmap in variants.items():
    res = {}
    for n in NONGR:
        R = races[n]
        if rpmap is None:
            box = R['prod_box']; order = R['prod_order']
        else:
            o = borda_order(R['rb'], rpmap[n]); box = S(o[:3]); order = o[:3]
        res[n] = dict(box=box, order=order, common=len(box & R['pub']), exact=(box == R['pub']))
    results[name] = res

# 参考: 元の再建BOX（上位3頭）をそのまま使う
ref = {n: dict(box=S(races[n]['fwd']), common=len(S(races[n]['fwd']) & races[n]['pub']), exact=S(races[n]['fwd']) == races[n]['pub']) for n in NONGR}
results['参考_元の再建BOXそのまま'] = ref
ref2 = {n: dict(box=S(boxreb[n]['box_NP_P2_gate'].split('-')), common=len(S(boxreb[n]['box_NP_P2_gate'].split('-')) & races[n]['pub']), exact=S(boxreb[n]['box_NP_P2_gate'].split('-')) == races[n]['pub']) for n in NONGR}
results['参考_作り直し再建BOXそのまま'] = ref2

summary = []
for name, res in results.items():
    row = {'案': name, 'BOX完全一致レース数(/11)': sum(v['exact'] for v in res.values()), '共通頭数合計(/33)': sum(v['common'] for v in res.values())}
    for lay in ['≤3歳', '≥4歳平場']:
        ns = [n for n in NONGR if races[n]['layer'] == lay]
        row[f'{lay} 一致R'] = f"{sum(res[n]['exact'] for n in ns)}/{len(ns)}"
        row[f'{lay} 共通頭数'] = f"{sum(res[n]['common'] for n in ns)}/{3*len(ns)}"
    summary.append(row)

# 出力
inp_rows = []
for n in range(1, 13):
    R = races[n]
    inp_rows.append({'race_no': n, 'layer': R['layer'], 'moisture_pct': R['moisture'], 'box_source': R['src'],
        'published_box': fmt(R['pub']), 'published_order': '-'.join(map(str, R['pub_order'])),
        'prod_app_box_order(合議前)': '-'.join(map(str, R['prod_order'])),
        'rb(馬番:順位)': ' '.join(f'{u}:{R["rb"][u]}' for u in R['horses']),
        'orig_rebuild_top3_rank順': '-'.join(map(str, R['fwd'])), 'orig_rebuild_top3_scores': '-'.join(map(str, R['fwd_scores'])),
        'box.csv': R['boxcsv'],
        'rebuilt_rp(馬番:順位, score_NP_blend順)': ' '.join(f'{u}:{variants["1_rebuilt_NP_blend"][n][u]}' for u in R['horses'])})
wcsv('inputs_ranks_20270102.csv', inp_rows)

per = []
for n in NONGR:
    R = races[n]
    row = {'race_no': n, 'layer': R['layer'], '公開BOX(合議)': fmt(R['pub']), '合議前の本番BOX': fmt(R['prod_box']), '元の再建上位3頭(順位順)': '-'.join(map(str, R['fwd']))}
    for name, res in results.items():
        row[name] = fmt(res[n]['box']); row[name + '_共通'] = res[n]['common']; row[name + '_一致'] = int(res[n]['exact'])
    per.append(row)
wcsv('per_race_comparison.csv', per)
wcsv('summary.csv', summary)

json.dump({'inputs_sha256': inputs, 'fwd_vs_boxcsv': checks,
           'layers': {n: races[n]['layer'] for n in races}}, open(OUT/'inputs_manifest.json', 'x'), ensure_ascii=False, indent=1)

for c in checks: print('fwd vs box.csv', c)
for row in summary: print(row)
print()
for row in per:
    print(row['race_no'], row['layer'], row['公開BOX(合議)'], '| prod', row['合議前の本番BOX'], '| orig', row['元の再建上位3頭(順位順)'], '||',
          ' | '.join(f"{row[k]}({row[k+'_共通']})" for k in results))
