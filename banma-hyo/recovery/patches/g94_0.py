import pathlib
p=pathlib.Path('ops/prod/graded_p4_apply.py'); s=p.read_text()

# 1) docstring note
s=s.replace("usage: graded_p4_apply.py --date YYYY-MM-DD [--mode live|dryrun] --prod-dir DIR",
"- 2027年1月1日 16:12 ユーザー判断: 本番の重賞には P4_basebag+P3rank を使う。model 列に対象モデル名を含む行だけを使う（表記ゆれは NFKC・小文字・空白除去の部分一致で吸収）。\n  対象モデルは環境変数 BANMA_GRADED_PROD_MODEL（既定 P4_basebag+P3rank）。NP_blend の行では差し替えない。\n  対象モデルの行が無い日・レースは本番のまま、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に理由を残す。\n  --copy-data-ro-after: 差し替えの後で /home/workdir/banma-v2-rebuild/data_ro/prod_scores_<YYYYMMDD>/ に graded_p4_boxes.csv と graded_p4_manifest.json を追加する（既存ファイルは上書きしない）。\nusage: graded_p4_apply.py --date YYYY-MM-DD [--mode live|dryrun] --prod-dir DIR [--model NAME] [--copy-data-ro-after]")

s=s.replace("OUT_MAN = 'graded_p4_manifest.json'\n",
"OUT_MAN = 'graded_p4_manifest.json'\nDATA_RO = pathlib.Path(os.environ.get('BANMA_DATA_RO', '/home/workdir/banma-v2-rebuild/data_ro'))\nDEFAULT_PROD_MODEL = 'P4_basebag+P3rank'\n\ndef mnorm(s): return re.sub(r'\\s+', '', unicodedata.normalize('NFKC', str(s or '')).lower())\n")

# 2) reader keeps all rows per rid
old_start=s.index("def read_p4(p, DN):")
old_end=s.index("def main():")
new_reader='''def read_p4(p, DN):
    """rid -> [行, ...]（同じレースに複数モデルの行がありうる）。"""
    rows = rcsv(p)
    if not rows: return {}, 'empty_file', [], False
    cols = {nk(c): c for c in rows[0].keys() if c is not None}
    has_model = any(k in cols for k in ('model', 'モデル', 'model_name'))
    out, notes = {}, []
    for q0 in rows:
        q = {k: q0.get(c) for k, c in cols.items()}
        rid = norm_rid(q, DN, cols)
        if rid is None: return None, 'no_race_key_column', [], has_model
        if not rid.startswith(DN): notes.append(f'別の日の行を無視: {rid}'); continue
        b = parse_box(q, cols)
        lay = ''
        for k in ('layer', '層', 'race_layer', 'レイヤー'):
            if k in cols: lay = str(q.get(k) or '')
        model = ''
        for k in ('model', 'モデル', 'model_name'):
            if k in cols: model = str(q.get(k) or '')
        lst = out.setdefault(rid, [])
        if any(x['model'] == model and x['box'] == b for x in lst):
            notes.append(f'重複行を無視: {rid} {model}'); continue
        lst.append({'box': b, 'layer': lay, 'model': model})
    return out, None, notes, has_model

def pick_model(p4, rid, target):
    """対象モデル名を model 列に含む行を返す。(行 or None, 理由)"""
    rows = p4.get(rid) or []
    if not rows: return None, 'rebuild_row_missing'
    t = mnorm(target)
    hit = [x for x in rows if t and t in mnorm(x['model'])]
    if not hit: return None, 'target_model_row_missing'
    boxes = {x['box'] for x in hit}
    if len(boxes) > 1: return None, 'target_model_rows_conflict'
    return hit[0], None

def copy_to_data_ro(DN, prod):
    dst = DATA_RO / f'prod_scores_{DN}'
    if not dst.is_dir(): return {'status': 'no_data_ro_copy', 'dir': str(dst)}
    res = {}
    for n in (OUT_CSV, OUT_MAN):
        src = prod / n
        if not src.is_file(): res[n] = 'source_missing'; continue
        if (dst / n).exists(): res[n] = 'exists_not_overwritten'; continue
        tmp = dst / f'.{n}.tmp{os.getpid()}'
        tmp.write_bytes(src.read_bytes())
        try: os.link(tmp, dst / n); res[n] = 'copied'
        except FileExistsError: res[n] = 'exists_not_overwritten'
        finally: tmp.unlink(missing_ok=True)
    return {'status': 'done', 'dir': str(dst), 'files': res}

'''
s=s[:old_start]+new_reader+s[old_end:]

s=s.replace("    ap.add_argument('--prod-dir', required=True)\n",
"    ap.add_argument('--prod-dir', required=True)\n    ap.add_argument('--model', default=os.environ.get('BANMA_GRADED_PROD_MODEL', DEFAULT_PROD_MODEL))\n    ap.add_argument('--copy-data-ro-after', action='store_true')\n")

s=s.replace('''    if (prod / OUT_CSV).exists() or (prod / OUT_MAN).exists():
        print(json.dumps({'status': 'already_saved', 'date': D, 'file': str(prod / OUT_CSV)}, ensure_ascii=False)); return 0''',
'''    target = a.model
    if (prod / OUT_CSV).exists() or (prod / OUT_MAN).exists():
        res = {'status': 'already_saved', 'date': D, 'file': str(prod / OUT_CSV)}
        if a.copy_data_ro_after: res['data_ro'] = copy_to_data_ro(DN, prod)
        print(json.dumps(res, ensure_ascii=False)); return 0''')

s=s.replace("    p4, why, notes, p4sha = None, None, [], None",
"    p4, why, notes, p4sha, has_model = None, None, [], None, False")
s=s.replace("p4sha = sha(p); p4, why, notes = read_p4(p, DN)", "p4sha = sha(p); p4, why, notes, has_model = read_p4(p, DN)")

old_mid_start=s.index("    if p4 is not None and not why and graded and not any(g in p4 for g in graded):")
old_mid_end=s.index("    out = []\n    for r in races:")
s=s[:old_mid_start]+'''    if p4 is not None and not why and not has_model:
        why = 'model_column_missing'
    if p4 is not None and not why:
        models_seen = sorted({x['model'] for v in p4.values() for x in v})
        if graded and not any(pick_model(p4, g, target)[0] for g in graded):
            why = 'target_model_rows_missing_for_day'
    skip_log = None
    race_skips = []
    if why:
        skip_log = log_skip(D, DN, a.mode, prod, why, {'expected': str(p), 'target_model': target, 'graded_races_prod': graded,
                                                     'models_in_file': sorted({x['model'] for v in (p4 or {}).values() for x in v})})
        p4 = {}
'''+s[old_mid_end:]

old_loop_start=s.index("        elif rid not in p4:\n            reason = '再建ファイルに無い重賞：本番のまま'")
old_loop_end=s.index("        out.append({'date': D, 'race_id': rid,")
s=s[:old_loop_start]+'''        else:
            q, miss = pick_model(p4, rid, target)
            if q is None:
                reason = {'rebuild_row_missing': '再建ファイルに無い重賞：本番のまま',
                          'target_model_row_missing': f'再建ファイルに対象モデル（{target}）の行が無い重賞：本番のまま',
                          'target_model_rows_conflict': f'対象モデル（{target}）の行が食い違う：本番のまま'}[miss]
                race_skips.append({'race_id': rid, 'reason': miss, 'models_for_race': [x['model'] for x in p4.get(rid, [])]})
            else:
                qb = q['box']; qlay = q['layer']; qmodel = q['model']
                field = set(horses.get(rid, []))
                if qb is None or len(qb) != 3 or len(set(qb)) != 3:
                    reason = '再建BOXが3頭でない：本番のまま'; race_skips.append({'race_id': rid, 'reason': 'invalid_box'})
                elif field and not qb <= field:
                    reason = '再建BOXに出走馬以外の馬番：本番のまま'; race_skips.append({'race_id': rid, 'reason': 'box_not_in_field'})
                else:
                    eff, src, reason = qb, 'rebuild_p4_graded', f'重賞：再建 {qmodel} に差し替え'
'''+s[old_loop_end:]

s=s.replace("eff, src, reason, qb, qlay = pb, 'prod', '', None, ''", "eff, src, reason, qb, qlay, qmodel = pb, 'prod', '', None, '', ''")
s=s.replace("'layer_agree': ('' if not qlay else int(qlay == r.get('layer'))), 'reason': reason})",
"'layer_agree': ('' if not qlay else int(qlay == r.get('layer'))), 'p4_model': qmodel, 'target_model': target, 'reason': reason})")

s=s.replace('''    man = {'kind': 'prod_graded_p4_replacement',''', '''    if race_skips and not why:
        skip_log = log_skip(D, DN, a.mode, prod, 'target_model_row_missing_for_some_races', {'expected': str(p), 'target_model': target, 'races': race_skips})
    man = {'kind': 'prod_graded_p4_replacement', 'target_model': target,''')
s=s.replace("'rule': '本番が重賞と判定したレースだけ、再建 box_p4_graded.csv の3頭BOXに差し替える。",
"'rule': '本番が重賞と判定したレースだけ、再建 box_p4_graded.csv のうち model 列に対象モデルを含む行の3頭BOXに差し替える。")
s=s.replace("'decision': '2027年1月1日 16:10 ユーザー「重賞は再建のを使おう」',",
"'decision': '2027年1月1日 16:10 ユーザー「重賞は再建のを使おう」、16:12 本番の重賞は P4_basebag+P3rank', 'race_skips': race_skips,")

s=s.replace('''    print(json.dumps({'status': 'saved_prod_only' if why else 'saved',''','''    res = {'status': 'saved_prod_only' if (why or (graded and not man['replaced_races'])) else 'saved',''')
s=s.replace('''                      'skip_log': skip_log, 'notes': notes}, ensure_ascii=False))
    return 0''','''                      'target_model': target, 'skip_log': skip_log, 'race_skips': race_skips, 'notes': notes}
    if a.copy_data_ro_after: res['data_ro'] = copy_to_data_ro(DN, prod)
    print(json.dumps(res, ensure_ascii=False))
    return 0''')
p.write_text(s)
