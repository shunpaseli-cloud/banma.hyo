#!/usr/bin/env python3
"""Recover lost /home/workdir/banma-hyo files from transcript dumps, terminal logs and saved tool outputs."""
import json, re, os, sys, glob, hashlib, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jsparse import P, collect_bindings
from extract_heredocs import heredocs, cwd_of, resolve

ROOT = '/workspace/banma-hyo'
REC = ROOT + '/recovery'
TR = REC + '/transcripts'
PREFIX = '/home/workdir/banma-hyo/'
L2_SKIP = ('validations/moisture_backfill_2019_2022_lambda2', 'validations/recency_weighted_20270101', 'data_dig_lambda2',
           'validations/adjusted_time_salvage_20270101_lambda2', 'validations/baseline_backfill_2019_2022_lambda2')
PROT = ['learned_model.json', 'learned_model_y_signals_p9.json', 'learned_model_rain.json']

cands = []
inventory = {}

def norm_rel(path):
    if not path: return None
    path = os.path.normpath(path)
    if not path.startswith(PREFIX): return None
    rel = path[len(PREFIX):]
    if not rel or rel.endswith('/'): return None
    return rel

def skipped(rel):
    return any(rel == d or rel.startswith(d + '/') for d in L2_SKIP)

def add(path, content, source, order, kind, status, note=''):
    rel = norm_rel(path)
    if rel is None or content is None: return
    if skipped(rel): return
    if os.path.basename(rel) in PROT: return
    cands.append(dict(rel=rel, content=content, source=source, order=order, kind=kind, status=status, note=note))

def load_msgs(fn):
    out = []
    for i, l in enumerate(open(fn, errors='replace').read().split('\n')):
        if l.startswith('{'):
            try: m = json.loads(l)
            except Exception: continue
            msg = m.get('message', m)
            cont = msg.get('content', [])
            if isinstance(cont, list):
                out.append((i + 1, cont))
    return out

PATH_RE = re.compile(r'/home/workdir/banma-hyo/[A-Za-z0-9_./\-]+')

def scan_shell(cmd, source, order, default_cwd=None):
    for p in PATH_RE.findall(cmd):
        rel = norm_rel(p.rstrip('.'))
        if rel: inventory.setdefault(rel, set()).add(source.split(' line ')[0].split(' (')[0])
    cc = cwd_of(cmd, default_cwd)
    for h in heredocs(cmd):
        p = resolve(h['target'], cc)
        if p and '$' not in h['target']:
            st = 'full' if h['complete'] else 'partial'
            add(p, h['body'], source, order, 'heredoc-append' if h['append'] else 'heredoc', st)

def scan_code(code, env, source, order):
    collect_bindings(code, env)
    for p in PATH_RE.findall(code):
        rel = norm_rel(p.rstrip('.'))
        if rel: inventory.setdefault(rel, set()).add(source.split(' line ')[0])
    for mm in re.finditer(r'\bwriteFile\s*\(\s*', code):
        p = P(code, env); p.i = mm.end()
        try: v, ok = p.value()
        except Exception: continue
        if not isinstance(v, dict): continue
        path = v.get('path'); c = v.get('contents')
        if isinstance(path, str) and isinstance(c, str) and '${' not in path:
            add(path, c, source, order, 'writeFile', 'full')
    for mm in re.finditer(r'command:\s*', code):
        p = P(code, env); p.i = mm.end()
        try: v, ok = p.value()
        except Exception: continue
        if isinstance(v, str): scan_shell(v, source, order)

SOURCES = [(TR + '/subagent_b31151c6_t211_transcript.txt', 't211(subagent b31151c6)'),
           (TR + '/lambda2.jsonl', 'lambda2 main'),
           (TR + '/heiko_rebuild.jsonl', 'heiko rebuild main'),
           (TR + '/other_sessions/anauma_hole_main_session_full.jsonl', 'anauma hole main')]
results = {}
cmds_of = {}
for fn, name in SOURCES:
    env = {}
    msgs = load_msgs(fn)
    uses = {}
    for ln, cont in msgs:
        for x in cont:
            if x.get('type') == 'tool_use':
                uses[x.get('id')] = (ln, x)
                inp = x.get('input')
                if isinstance(inp, dict):
                    if isinstance(inp.get('code'), str):
                        scan_code(inp['code'], env, f'{name} line {ln}', ln)
                    if isinstance(inp.get('command'), str):
                        scan_shell(inp['command'], f'{name} line {ln}', ln)
    for ln, cont in msgs:
        for x in cont:
            if x.get('type') == 'tool_result':
                u = uses.get(x.get('tool_use_id'))
                res = x.get('result', '')
                if not isinstance(res, str): res = json.dumps(res, ensure_ascii=False)
                results[(name, ln)] = res
                if u:
                    cmds_of[(name, ln)] = (u[0], inp)

term_out = {}
for fn in sorted(glob.glob(TR + '/terminal_logs/*.txt')):
    s = open(fn, errors='replace').read()
    i = s.find('\ncommand:')
    if i < 0: continue
    rest = s[i + len('\ncommand:'):]
    m = re.search(r'\n(?=[a-z_]+:)', rest)
    try: cmd = json.loads(rest[:m.start()].strip())
    except Exception: continue
    cwdm = re.search(r'^cwd: "(.*)"$', s, re.M)
    tm = re.search(r'^started_at: (\S+)', s, re.M)
    src = f'terminal_logs/{os.path.basename(fn)}' + (f' ({tm.group(1)})' if tm else '')
    scan_shell(cmd, src, 10**6, cwdm.group(1) if cwdm else None)
    j = s.find('\n---\n', m.end() + i)
    body = s[j + 5:] if j >= 0 else ''
    k = body.rfind('\n---\nexit_code')
    if k >= 0: body = body[:k]
    term_out[os.path.basename(fn)] = (cmd, body, src)

def strip_wrap(res):
    t = res
    t = re.sub(r'^<cursor_untrusted_data_redacted[^>]*>\n', '', t)
    t = re.sub(r'\n\[kept\][^\n]*\n?</cursor_untrusted_data_redacted>\s*$', '\n', t)
    t = re.sub(r'</cursor_untrusted_data_redacted>\s*$', '', t)
    return t

def get_res(name, ln):
    return strip_wrap(results.get((name, ln), ''))

T = 't211(subagent b31151c6)'
printed_log = []

def slice_between(text, start_marker, end_marker=None, start_after=False):
    a = text.find(start_marker)
    if a < 0: return None
    if start_after: a = a + len(start_marker)
    if end_marker is None:
        return text[a:]
    b = text.find(end_marker, a)
    if b < 0: return None
    return text[a:b]

def add_printed(rel_path, content, source, status, note=''):
    if content is None:
        printed_log.append((rel_path, source, 'NOT FOUND markers'))
        return
    content = content.strip('\n') + '\n'
    add(PREFIX + rel_path, content, source, 0, 'printed', status, note)
    printed_log.append((rel_path, source, f'{status} {len(content.encode())}B {content.count(chr(10))} lines'))

t = get_res(T, 6)
c = slice_between(t, '# ばん馬表 検証・試算 行動規範', '\nanauma\n')
add_printed('behavior_norms.md', c, f'{T} result line 6 (cat behavior_norms.md | head -40)', 'full', 'printed in full (head -40 not reached)')

t = get_res(T, 12)
c = slice_between(t, '36 dump_baseline.py\n', None, start_after=True)
add_printed('validations/one_hit_vs_zero_hit_20261228/dump_baseline.py', c, f'{T} result line 12 (cat dump_baseline.py | head -200)', 'full', 'wc -l = 36')

t = get_res(T, 14)
c = slice_between(t, '179 engine.py\n', None, start_after=True)
add_printed('validations/continuous_moisture_feature_20261228/engine.py', c, f'{T} result line 14 (cat engine.py)', 'full', 'wc -l = 179')

t = get_res(T, 16)
c = slice_between(t, '#!/usr/bin/env python3\n"""Baseline reproduction', '\n=====\n')
add_printed('validations/feature29_importance_20261227/baseline_check.py', c, f'{T} result line 16 (cat baseline_check.py)', 'full', 'wc -l = 87')
c = slice_between(t, '\n=====\n', None, start_after=True)
add_printed('validations/feature29_importance_20261227/capture_walkforward_models.py', c, f'{T} result line 16 (cat capture_walkforward_models.py)', 'full', 'wc -l = 79')

t = get_res(T, 18)
c = slice_between(t, '76 build_replay.py\n', '\n=====\n', start_after=True)
add_printed('validations/jockey_penalty_prod_20261227/build_replay.py', c, f'{T} result line 18 (cat build_replay.py)', 'full', 'wc -l = 76')

t = get_res(T, 28)
c = slice_between(t, '#!/usr/bin/env python3', "\n['rid', 'date', 'layer', 'method', 'source', 'modeled'")
add_printed('validations/retrain_prevweight_jockey_20261228/retrain_and_rank.py', c, f'{T} result line 28 (sed -n 1,200p retrain_and_rank.py | head -170)', 'partial', 'first ~170 lines only; remainder not in any readable record')

for (name, ln), txt in results.items():
    if name != T: continue
    u = cmds_of.get((name, ln))
    code = (u[1].get('code') or '') if u and isinstance(u[1], dict) else ''
    if 'cat scripts/morning_align_trial.py' in code:
        t = strip_wrap(txt)
        m = re.search(r'^\s*(\d+) scripts/morning_align_trial\.py\n', t, re.M)
        if m:
            c = t[m.end():]
            k = c.find('\n{')
            if k >= 0: c = c[:k]
            n = int(m.group(1))
            st = 'full' if c.strip('\n').count('\n') + 1 >= n else 'partial'
            add_printed('validations/leak_check_20270101/scripts/morning_align_trial.py', c, f'{T} result line {ln} (cat scripts/morning_align_trial.py | head -150)', st, f'wc -l = {n}')

t = get_res(T, 125)
c = slice_between(t, '#!/usr/bin/env bash\n# 開催日の朝', '\nlib:\n')
nl = c.count('\n') + 1 if c else 0
add_printed('ops/run_prod_prediction_save.sh', c, f'{T} result line 125 (cat run_prod_prediction_save.sh | head -120)', 'partial' if nl < 120 else 'full', f'printed {nl} lines; head -120 limit; later edits (h_static wiring) not included')
k = t.find('\n{\n')
c = t[k + 1:] if k >= 0 else None
if c is not None:
    k = c.rfind('}')
    c = c[:k + 1]
add_printed('ops/prod/consensus_rain_prod.json', c, f'{T} result line 125 (cat prod/consensus_rain_prod.json | head -60)', 'full', 'check JSON validity')

t = get_res(T, 129)
c = slice_between(t, '\n=====\n', None, start_after=True)
trunc = 'full output in outputs' in results.get((T, 129), '')
add_printed('ops/prod/consensus_rain_apply.py', c, f'{T} result line 129 (cat ops/prod/consensus_rain_apply.py)', 'partial' if trunc else 'full', 'full cat' + (' but result truncated' if trunc else ''))

t = get_res(T, 162)
if t.strip():
    add_printed('ops/prod/consensus_rain_apply.py.lines20-125_fragment', t, f'{T} result line 162 (sed -n 20,125p consensus_rain_apply.py)', 'partial', 'fragment lines 20-125')

t = get_res(T, 133)
c = slice_between(t, '6125 PUBLISH_PREDICTIONS.md\n', None, start_after=True)
add_printed('ops/PUBLISH_PREDICTIONS.md', c, f'{T} result line 133 (sed -n 1,200p PUBLISH_PREDICTIONS.md | head -150)', 'partial', 'file was 6125 bytes; later addenda appended')

for (name, ln), txt in results.items():
    if name != T: continue
    u = cmds_of.get((name, ln))
    code = (u[1].get('code') or '') if u and isinstance(u[1], dict) else ''
    for key in ['run_shadow_settle.sh', 'COMMENT_BRIEF', 'three_way_settle.py', 'prod/settle.py', 'material_pack.md', 'apply_0102_consensus.py', 'deploy_ghpages.sh']:
        if key in code and re.search(r'\b(cat|sed -n|head)\b', code):
            printed_log.append((key, f'{T} result line {ln}', 'CMD: ' + code.replace('\n', ' | ')[:260]))

if '226256.txt' in term_out:
    cmd, body, src = term_out['226256.txt']
    c = slice_between(body, '# ルーチン用プロンプト書き換え案', '\n### search rebuild boxes')
    add_printed('ops/ROUTINE_PROMPTS.md', c, src + ' (cat ops/ROUTINE_PROMPTS.md)', 'full', 'terminal capture; check for cut lines')

def sha(b): return hashlib.sha256(b).hexdigest()

by_rel = {}
for c in cands:
    by_rel.setdefault(c['rel'], []).append(c)

def write_new(path, data):
    if isinstance(data, str): data = data.encode()
    base = path
    n = 0
    while os.path.exists(path):
        if open(path, 'rb').read() == data:
            return path, 'identical-exists'
        n += 1
        d, f = os.path.split(base)
        stem, ext = os.path.splitext(f)
        path = os.path.join(d, f'{stem}.recovered{"" if n == 1 else n}{ext}')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'xb') as fh:
        fh.write(data)
    return path, 'written'

manifest = []
for rel, lst in sorted(by_rel.items()):
    lst_sorted = sorted(lst, key=lambda c: (c['order']))
    fulls = [c for c in lst_sorted if c['status'] == 'full' and not c['kind'].endswith('append')]
    chosen = fulls[-1] if fulls else lst_sorted[-1]
    vpath = os.path.join(REC, 'verbatim', rel)
    vp, vst = write_new(vpath, chosen['content'])
    uniq = []
    for c in lst_sorted:
        if c is chosen: continue
        if c['content'] == chosen['content']: continue
        if any(c['content'] == u['content'] for u in uniq): continue
        uniq.append(c)
    for i, c in enumerate(uniq, 1):
        d, f = os.path.split(rel)
        stem, ext = os.path.splitext(f)
        vpth = os.path.join(REC, 'versions', d, f'{stem}.v{i}{ext}')
        write_new(vpth, c['content'])
    content = chosen['content']
    rewritten = content.replace('/home/workdir/banma-hyo', '/workspace/banma-hyo').replace('/home/workdir/banma-v2-rebuild', '/workspace/banma-v2-rebuild')
    target = os.path.join(ROOT, rel)
    status = chosen['status']
    note = chosen['note']
    if os.path.exists(target):
        same = open(target, 'rb').read() == rewritten.encode()
        d, f = os.path.split(target)
        stem, ext = os.path.splitext(f)
        if status == 'partial' and not same:
            target = os.path.join(d, f'{stem}.recovered_from_output{ext}')
        else:
            target = os.path.join(d, f'{stem}.recovered{ext}')
        note = (note + '; ' if note else '') + ('target existed (identical content)' if same else 'target existed (rebuilt by another agent); saved beside it')
    rp, wst = write_new(target, rewritten)
    manifest.append(dict(original_path=PREFIX + rel, restored_path=rp, verbatim_path=vp, source=chosen['source'],
                         kind=chosen['kind'], versions=len(lst_sorted), bytes=len(chosen['content'].encode()),
                         lines=chosen['content'].count('\n') + (0 if chosen['content'].endswith('\n') else 1),
                         status=status, sha256=sha(chosen['content'].encode()), note=note))

mp = os.path.join(REC, 'MANIFEST.csv')
if os.path.exists(mp): mp = os.path.join(REC, 'MANIFEST.recovered.csv')
with open(mp, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(manifest[0].keys()))
    w.writeheader()
    for r in manifest: w.writerow(r)

inv_path = os.path.join(REC, 'referenced_paths_inventory.csv')
with open(inv_path, 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['original_path', 'mentioned_in', 'recovered'])
    for rel in sorted(inventory):
        w.writerow([PREFIX + rel, ' '.join(sorted(inventory[rel])), 'yes' if rel in by_rel else ''])

print('manifest', mp, len(manifest))
from collections import Counter
print(Counter(r['status'] for r in manifest))
for r in manifest:
    print(r['status'], r['kind'], r['bytes'], r['lines'], r['original_path'], '->', r['restored_path'].replace(ROOT + '/', ''), '|', r['note'][:90])
print('--- printed log')
for p in printed_log: print(p)
print('inventory paths', len(inventory))
