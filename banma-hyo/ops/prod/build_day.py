#!/usr/bin/env python3
"""ばん馬表 当日BOXの組み立て（復旧版 2027-01-01 再実装）。

土台（本番アプリ or 静的基準H）の順位に、重賞の再建P4差し替え＋メムロボブサップ固定、
非重賞の雨帯合議R1（Borda）、乾のF1一致優先（確定形のみ・入力がある場合）を重ね、
apply_box_override.py 用の overrides.json と boxes.csv を出す。見送りはしない。

水分帯（朝の moisture_model_pct）: 乾 <1.8 / 雨 1.8以上3.0未満 / 重 3.0以上
--rule current : 重賞=P4+固定、雨帯=合議R1、その他=土台BOX（1月1日 19:50時点の本番）
--rule kakutei : 上に加え乾=F1一致優先（--f1 必須、無ければ土台のまま＋明記）、重=土台のまま

入力が無い部分はその部分だけ土台BOXにフォールバックし、boxes.csv・log・コメントに明記する:
  P4 無し → 重賞は土台BOX（メムロボブサップ固定ガードは維持）
  NP_blend 無し（レース単位）→ 雨帯は土台BOX
"""
import argparse, csv, json, pathlib, sys, unicodedata
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
OPS = pathlib.Path(__file__).resolve().parents[1]
FIXED = json.loads((OPS / 'prod' / 'fixed_horses.json').read_text())
NFKC = lambda s: unicodedata.normalize('NFKC', str(s or '')).strip()

def band_of(m):
    if m is None: return 'unknown'
    return 'dry' if m < 1.8 else ('rain' if m < 3.0 else 'heavy')
BAND_JA = {'dry': '乾', 'rain': '雨帯', 'heavy': '重', 'unknown': '不明'}

def read_csv(p):
    with open(p, newline='', encoding='utf-8-sig') as f: return list(csv.DictReader(f))

def pick(cols, cands, what, explicit=None):
    if explicit:
        if explicit not in cols: raise SystemExit(f'{what}: 列 {explicit} が無い（列: {cols}）')
        return explicit
    low = {c.lower(): c for c in cols}
    for c in cands:
        if c.lower() in low: return low[c.lower()]
    raise SystemExit(f'{what}: 列が判別できない。候補 {cands} / 実際 {cols}')

def norm_rid(date, v):
    v = str(v).strip()
    if '-R' in v: return v
    if v.isdigit() and len(v) <= 2: return f"{date.replace('-', '')}-R{int(v):02d}"
    if len(v) >= 10 and v[:8].isdigit():  # 例 20270102_08 / 2027010208
        return f"{v[:8]}-R{int(v[-2:]):02d}"
    raise SystemExit(f'race_id を解釈できない: {v}')

def ranks_from_scores(rows, rid_c, u_c, s_c, date, higher_better=True, rank_col=None):
    """{race_id: [(umaban, rank_value)] sorted best first}"""
    out = {}
    for r in rows:
        rid = norm_rid(date, r[rid_c]); u = int(float(r[u_c]))
        if rank_col: key = float(r[rank_col])
        else:
            v = r[s_c]
            if v in ('', None): continue
            key = -float(v) if higher_better else float(v)
        out.setdefault(rid, []).append((key, u))
    return {rid: [u for _, u in sorted(v)] for rid, v in out.items()}

# ---------- 土台 ----------
def prod_app_order(row):
    """本番アプリの順位: BOX3頭（BOX順）を先頭に、残りは BOX 方式のスコア順（age4_elo→u、それ以外→pred_rank）。"""
    sm = row['selection_meta']; box = [t['umaban'] for t in sm['top3']]
    preds = row['predictions']; um = lambda h: int(h['horse_id'].rsplit('-', 1)[1])
    rest = None
    if sm.get('box_method') == 'age4_elo' and (sm.get('age4_elo_box') or {}).get('scores'):
        sc = sorted(sm['age4_elo_box']['scores'], key=lambda s: (-s['u'], s['umaban']))
        rest = [s['umaban'] for s in sc]
    if not rest or set(rest) != {um(h) for h in preds}:
        rest = [um(h) for h in sorted(preds, key=lambda h: (h['pred_rank'], um(h)))]
    return box + [u for u in rest if u not in box]

def load_base(a, date):
    kind, _, path = a.base.partition(':')
    names, order, rows_by = {}, {}, {}
    if kind in ('prod_snapshot', 'prod_rows'):
        d = json.loads(pathlib.Path(path).read_text())
        rows = d['races'] if 'races' in d else d['rows']
        for r in rows:
            if r['race_date'] != date or r.get('prediction_status') != 'available': continue
            sm = r['selection_meta']
            # 既に重賞差し替え済みの保存版なら差し替え前の本番BOXに戻して土台にする
            gr = sm.get('graded_replacement') or {}; cr = sm.get('consensus_rain') or {}; bp = sm.get('box_pipeline') or {}
            orig = None
            if bp.get('base') == '本番アプリ' and bp.get('base_box'): orig = [int(x) for x in bp['base_box'].split('-')]
            elif gr.get('applied') and gr.get('prod_orig_top3'): orig = list(gr['prod_orig_top3'])
            elif cr.get('prod_app_box_order'): orig = list(cr['prod_app_box_order'])
            if orig:
                r = json.loads(json.dumps(r)); pu = {int(h['horse_id'].rsplit('-', 1)[1]): h for h in r['predictions']}
                r['selection_meta']['top3'] = [{'umaban': u, 'name': pu[u]['name']} for u in orig]
            order[r['race_id']] = prod_app_order(r); rows_by[r['race_id']] = r
            names[r['race_id']] = {int(h['horse_id'].rsplit('-', 1)[1]): h['name'] for h in r['predictions']}
        label = '本番アプリ'
    elif kind == 'h_csv':
        rows = read_csv(path); cols = list(rows[0].keys())
        rid_c = pick(cols, ['race_id', 'rid', 'race'], '土台H race_id', a.h_rid_col)
        u_c = pick(cols, ['umaban', 'horse_no', 'uma', '馬番'], '土台H 馬番', a.h_umaban_col)
        rank_c = None; s_c = None
        if a.h_rank_col: rank_c = a.h_rank_col
        else: s_c = pick(cols, ['score', 'h_score', 'H', 'score_final', 'o_h50', 'p'], '土台H スコア', a.h_score_col)
        order = ranks_from_scores(rows, rid_c, u_c, s_c, date, not a.h_lower_better, rank_c)
        nm_c = next((c for c in cols if c.lower() in ('name', 'horse_name', '馬名')), None)
        for r in rows:
            if nm_c: names.setdefault(norm_rid(date, r[rid_c]), {})[int(float(r[u_c]))] = r[nm_c]
        label = '基準H'
        # 行（コメント・自信度）は本番アプリの保存版から借りる
        if a.rows_from:
            d = json.loads(pathlib.Path(a.rows_from).read_text())
            for r in (d['races'] if 'races' in d else d['rows']):
                if r['race_date'] == date: rows_by[r['race_id']] = r; names.setdefault(r['race_id'], {int(h['horse_id'].rsplit('-', 1)[1]): h['name'] for h in r['predictions']})
    else:
        raise SystemExit('--base は prod_snapshot:<json> / prod_rows:<json> / h_csv:<csv>')
    return label, order, names, rows_by

# ---------- 再建側 ----------
def load_np(a, date):
    if not a.np or a.np == 'none': return {}, 'なし'
    if a.np.startswith('substitute-meta:'):
        return {}, 'substitute'
    p = pathlib.Path(a.np)
    if not p.exists(): return {}, f'未着（{p}）'
    rows = read_csv(p); cols = list(rows[0].keys())
    rid_c = pick(cols, ['race_id', 'rid', 'race'], 'NP race_id', a.np_rid_col)
    u_c = pick(cols, ['umaban', 'horse_no', 'uma', '馬番'], 'NP 馬番', a.np_umaban_col)
    if a.np_rank_col or 'np_blend_rank' in [c.lower() for c in cols]:
        rc = a.np_rank_col or next(c for c in cols if c.lower() == 'np_blend_rank')
        return ranks_from_scores(rows, rid_c, u_c, None, date, True, rc), str(p)
    s_c = pick(cols, ['NP_blend', 'np_blend', 'np_blend_score', 'score'], 'NP スコア', a.np_score_col)
    return ranks_from_scores(rows, rid_c, u_c, s_c, date, True), str(p)

def load_p4(a, date):
    if not a.p4 or a.p4 == 'none': return {}, 'なし'
    if a.p4.startswith('substitute-meta:'):
        m = json.loads(pathlib.Path(a.p4.split(':', 1)[1]).read_text())['meta']
        snap = json.loads(pathlib.Path(a.p4.split(':', 1)[1]).read_text())
        out = {}
        for r in snap['races']:
            gr = r.get('selection_meta', {}).get('graded_replacement') or {}
            if r['race_date'] == date and gr.get('applied'): out[r['race_id']] = list(gr['new_top3'])
        return out, 'substitute-meta（公開版 selection_meta.graded_replacement.new_top3。再建 box_p4_graded.csv は消失）'
    p = pathlib.Path(a.p4)
    if not p.exists(): return {}, f'未着（{p}）'
    rows = read_csv(p); cols = list(rows[0].keys())
    rid_c = pick(cols, ['race_id', 'rid', 'race'], 'P4 race_id')
    out = {}
    bc = next((c for c in cols if c.lower() in ('box', 'box_p4', 'p4_box')), None)
    if all(c in cols for c in ('umaban1', 'umaban2', 'umaban3')):
        for r in rows: out[norm_rid(date, r[rid_c])] = [int(r['umaban1']), int(r['umaban2']), int(r['umaban3'])]
    elif bc:
        for r in rows:
            out[norm_rid(date, r[rid_c])] = [int(x) for x in str(r[bc]).replace(' ', '').replace('ー', '-').split('-') if x]
    else:
        u_c = pick(cols, ['umaban', 'horse_no', '馬番'], 'P4 馬番'); rk = pick(cols, ['rank', 'p4_rank', 'box_rank'], 'P4 順位')
        tmp = {}
        for r in rows: tmp.setdefault(norm_rid(date, r[rid_c]), []).append((float(r[rk]), int(float(r[u_c]))))
        out = {k: [u for _, u in sorted(v)[:3]] for k, v in tmp.items()}
    return out, str(p)

def substitute_consensus(path, date):
    snap = json.loads(pathlib.Path(path).read_text()); out = {}
    for r in snap['races']:
        cr = (r.get('selection_meta') or {}).get('consensus_rain')
        if r['race_date'] == date and cr and cr.get('box_source') == 'consensus_r1':
            out[r['race_id']] = cr.get('new_box_order') or [t['umaban'] for t in r['selection_meta']['top3']]
    return out

def borda_r1(base_order, np_order):
    """R1: 土台順位＋NP_blend順位の和が小さい順。同点は土台順位→馬番の小さい方。"""
    br = {u: i + 1 for i, u in enumerate(base_order)}; nr = {u: i + 1 for i, u in enumerate(np_order)}
    common = [u for u in base_order if u in nr]
    if len(common) < 3 or len(common) < len(base_order) - 0: 
        missing = [u for u in base_order if u not in nr]
        if missing: return None, f'合議相手に無い馬 {missing}'
    ranked = sorted(common, key=lambda u: (br[u] + nr[u], br[u], u))
    return ranked[:3], None

def memrobo_guard(box, names):
    fixed = [NFKC(x) for x in FIXED['fixed_horses']]
    for u, n in names.items():
        if NFKC(n) in fixed and u not in box:
            return box[:2] + [u], f'{NFKC(n)}（{u}番）がBOXにいないので3頭目 {box[2]}番と入替'
    return box, None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--base', required=True)
    ap.add_argument('--rows-from', help='h_csv のときコメント・自信度を借りる本番アプリ保存版 JSON')
    ap.add_argument('--races', help='出走表 JSON（層の判定用。無ければ行の predictions から）')
    ap.add_argument('--moisture-json', help='{race_id: moisture_model_pct}。無ければ行の moisture.model_selection_pct')
    ap.add_argument('--np', help='合議の相手（既定は再建 NP_blend）。CSV: race_id,umaban,＋スコア列 or 順位列 / none / substitute-meta:<公開snapshot>')
    ap.add_argument('--p4'); ap.add_argument('--f1'); ap.add_argument('--h-base', help='確定形の土台 基準H の CSV（一部レースだけでも可）')
    ap.add_argument('--partner-label', default='再建NP_blend')
    ap.add_argument('--keep-published-consensus', action='store_true', help='合議相手が無いとき、土台が本番アプリのレースは公開済みの合議BOXを維持')
    ap.add_argument('--rule', choices=['current', 'kakutei'], default='current')
    ap.add_argument('--h-rid-col'); ap.add_argument('--h-umaban-col'); ap.add_argument('--h-score-col'); ap.add_argument('--h-rank-col'); ap.add_argument('--h-lower-better', action='store_true')
    ap.add_argument('--np-rid-col'); ap.add_argument('--np-umaban-col'); ap.add_argument('--np-score-col'); ap.add_argument('--np-rank-col')
    ap.add_argument('--meta-key', default=None); ap.add_argument('--out', required=True)
    a = ap.parse_args(); date = a.date
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    label, base, names, rows = load_base(a, date)
    base_label = {rid: label for rid in base}
    if a.h_base:  # 確定形: 基準Hの順位で土台を置き換える（CSVにあるレースだけ。無いレースは本番アプリのまま）
        hb = argparse.Namespace(**{**vars(a), 'base': 'h_csv:' + a.h_base, 'rows_from': None})
        _, horder, hnames, _ = load_base(hb, date)
        for rid, o in horder.items():
            if rid in base and set(o) != set(base[rid]): sys.exit(f'基準Hの馬番が出走表と合わない: {rid} H{sorted(o)} / {sorted(base[rid])}')
            base[rid] = o; base_label[rid] = '基準H'
            for u, n in hnames.get(rid, {}).items(): names.setdefault(rid, {}).setdefault(u, n)
    npr, np_src = load_np(a, date); p4, p4_src = load_p4(a, date)
    sub_cons = substitute_consensus(a.np.split(':', 1)[1], date) if (a.np or '').startswith('substitute-meta:') else None
    f1 = {}
    if a.f1 and pathlib.Path(a.f1).exists():
        for r in read_csv(a.f1): f1[norm_rid(date, r['race_id'])] = [int(x) for x in r['box'].split('-')]
    moist = json.loads(pathlib.Path(a.moisture_json).read_text()) if a.moisture_json else {}
    races = {r['race_id']: r for r in json.loads(pathlib.Path(a.races).read_text())} if a.races else {}
    now = datetime.now(JST).replace(microsecond=0).isoformat()
    res, log = [], []
    for rid in sorted(base):
        order = base[rid]; row = rows.get(rid); nm = names.get(rid, {}); label = base_label[rid]
        rname = NFKC((races.get(rid) or {}).get('name') or (row or {}).get('race_name') or '')
        rlayer = (races.get(rid) or {}).get('layer')
        # 重賞: 出馬表の層 O_graded（重賞キーワード判定）を優先。「ばんえい記念まであと○日」は本番どおり平場。
        if rlayer: graded = rlayer == 'O_graded' and 'ばんえい記念まであと' not in rname
        else: graded = '重賞' in rname or '重賞' in NFKC((row or {}).get('race_name'))
        ages = [e.get('age') for e in (races.get(rid) or {}).get('entries', [])]
        layer = '重賞' if graded else ('≤3歳' if any(x is not None and x <= 3 for x in ages) else ('≥4歳平場' if ages else '不明'))
        m = moist.get(rid)
        if m is None and row: m = (row.get('moisture') or {}).get('model_selection_pct')
        band = band_of(m)
        base_box = order[:3]; box = base_box; src = 'base'; note = []
        if graded:
            if rid in p4: box = p4[rid]; src = 'rebuild_p4_graded'
            else: note.append(f'P4未着のため{label}BOX（{p4_src}）')
            box, g = memrobo_guard(box, nm)
            if g: note.append(g); src += '+fixed'
        elif band == 'rain':
            if sub_cons is not None:
                if rid in sub_cons: box = sub_cons[rid]; src = 'consensus_r1(substitute-meta)'
                else: note.append('合議の代替値なし（公開版に consensus_r1 行なし）')
            elif rid in npr:
                c, err = borda_r1(order, npr[rid])
                if c: box = c; src = 'consensus_r1'
                else: note.append(f'合議不可（{err}）のため{label}BOX')
            elif a.keep_published_consensus and label == '本番アプリ' and row and ((row['selection_meta'].get('consensus_rain') or {}).get('box_source') == 'consensus_r1'):
                cr = row['selection_meta']['consensus_rain']
                box = cr.get('new_box_order') or [t['umaban'] for t in row['selection_meta']['top3']]; src = 'consensus_r1(published)'
                note.append(f'{a.partner_label} 未着のため公開済みの合議BOX（本番アプリ＋再建NP_blend）を維持')
            else: note.append(f'{a.partner_label} 未着のため{label}BOX（{np_src}）')
        elif band == 'dry' and a.rule == 'kakutei':
            if rid in f1:
                # F1一致優先: 定義の確定待ち。入力された F1 BOX をそのまま採用する口だけ用意。
                box = f1[rid]; src = 'f1_agree'
            else: note.append('F1入力なしのため土台BOX')
        res.append({'race_id': rid, 'layer': layer, 'moisture': m, 'band': BAND_JA[band], 'base': label,
                    'base_box': '-'.join(map(str, base_box)), 'final_box': '-'.join(map(str, box)), 'source': src,
                    'changed': box != base_box if src != 'base' else False, 'note': ' / '.join(note)})
    with open(out / 'boxes.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
    # overrides.json（保存版の行に対して BOX を載せ替える）
    ov = {'meta_key': a.meta_key or f"box_pipeline_{date.replace('-', '')}",
          'meta_value': {'rule': a.rule, 'base': label, 'np_source': np_src, 'p4_source': p4_src, 'built_at': now,
                         'fallbacks': [r for r in res if r['note']]},
          'race_meta_key': 'box_pipeline', 'races': {}}
    for r in res:
        row = rows.get(r['race_id'])
        if not row: continue
        new = [int(x) for x in r['final_box'].split('-')]; cur = [t['umaban'] for t in row['selection_meta']['top3']]
        o = {'box': new, 'race_meta': r}
        if new != cur:
            nm = names.get(r['race_id'], {})
            t = lambda bx: '−'.join(f'{u}番{nm.get(u, "")}' for u in bx)
            o['old_box_text'] = f'主買い目は三連単三頭ボックス6点（{t(cur)}の全順列）'
            o['new_box_text'] = f'主買い目は三連単三頭ボックス6点（{t(new)}の全順列）'
            kind = {'consensus_r1': '雨帯合議BOX', 'rebuild_p4_graded': '重賞P4', 'f1_agree': '乾F1一致', 'base': f"{r['base']}土台"}.get(r['source'].split('+')[0].split('(')[0], r['source'])
            o['comment_append'] = f' 【{kind}】朝の水分{r["moisture"]}%（{r["band"]}）。BOXを{"・".join(f"{u}番" for u in new)}に差し替え（元のBOXは{"・".join(f"{u}番" for u in cur)}）。自信度・推奨・軸は本番アプリの値。' + (f' 注：{r["note"]}' if r['note'] else '')
        elif r['note']:
            o['comment_append'] = f' 注：{r["note"]}'
        ov['races'][r['race_id']] = o
    (out / 'overrides.json').write_text(json.dumps(ov, ensure_ascii=False, indent=1) + '\n')
    (out / 'build_log.json').write_text(json.dumps({'at': now, 'args': vars(a), 'np_source': np_src, 'p4_source': p4_src, 'results': res}, ensure_ascii=False, indent=1) + '\n')
    for r in res: print(r['race_id'], r['layer'], r['band'], r['base_box'], '->', r['final_box'], r['source'], r['note'])

if __name__ == '__main__':
    main()
