#!/usr/bin/env python3
import json, re, os, sys, glob, hashlib, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jsparse import P, collect_bindings
from extract_heredocs import heredocs, cwd_of, resolve

ROOT = '/workspace/banma-hyo'
REC = ROOT + '/recovery'
TR = REC + '/transcripts'
PREFIX = '/home/workdir/banma-hyo/'
SKIP_DIRS = ('moisture_backfill_2019_2022_lambda2', 'recency_weighted_20270101', 'data_dig_lambda2', 'adjusted_time_salvage_20270101_lambda2', 'baseline_backfill_2019_2022_lambda2')

cands = []  # dict(path, content, source, order, kind, complete)

def add(path, content, source, order, kind, complete=True, append=False):
    if not path or content is None: return
    path = os.path.normpath(path)
    if not path.startswith(PREFIX): return
    rel = path[len(PREFIX):]
    if any(rel.startswith('validations/' + d) or rel.startswith(d) for d in SKIP_DIRS): return
    if rel.endswith('/') or not rel: return
    cands.append(dict(path=path, rel=rel, content=content, source=source, order=order, kind=kind, complete=complete, append=append))

def load_jsonl_msgs(fn):
    out = []
    for i, l in enumerate(open(fn, errors='replace').read().split('\n')):
        if l.startswith('{'):
            try: m = json.loads(l)
            except Exception: continue
            msg = m.get('message', m)
            cont = msg.get('content', [])
            if isinstance(cont, list):
                out.append((i + 1, m.get('position'), cont))
    return out

def scan_code(code, env, source, order):
    collect_bindings(code, env)
    for mm in re.finditer(r'\bwriteFile\s*\(\s*', code):
        p = P(code, env); p.i = mm.end()
        try: v, ok = p.value()
        except Exception: continue
        if not isinstance(v, dict): continue
        path = v.get('path'); c = v.get('contents')
        if isinstance(path, str) and isinstance(c, str) and '${' not in path:
            add(path, c, source, order, 'writeFile')
    # shell commands embedded
    for mm in re.finditer(r'command:\s*', code):
        p = P(code, env); p.i = mm.end()
        try: v, ok = p.value()
        except Exception: continue
        if isinstance(v, str):
            scan_shell(v, source, order)

def scan_shell(cmd, source, order, default_cwd=None):
    cc = cwd_of(cmd, default_cwd)
    for h in heredocs(cmd):
        p = resolve(h['target'], cc)
        if p and p.startswith('/home/workdir/banma-hyo') and '$' not in h['target']:
            add(p, h['body'], source, order, 'heredoc-append' if h['append'] else 'heredoc', h['complete'], h['append'])

# transcripts (jsonl-like)
for fn, name in [(TR + '/subagent_b31151c6_t211_transcript.txt', 't211 subagent b31151c6'),
                 (TR + '/lambda2.jsonl', 'lambda2 main'),
                 (TR + '/heiko_rebuild.jsonl', 'heiko rebuild main'),
                 (TR + '/other_sessions/anauma_hole_main_session_full.jsonl', 'anauma hole main')]:
    env = {}
    for ln, pos, cont in load_jsonl_msgs(fn):
        for x in cont:
            if x.get('type') == 'tool_use':
                inp = x.get('input')
                if isinstance(inp, dict):
                    if isinstance(inp.get('code'), str):
                        scan_code(inp['code'], env, f'{name} line {ln}', ln)
                    if isinstance(inp.get('command'), str):
                        scan_shell(inp['command'], f'{name} line {ln}', ln)
                    if isinstance(inp.get('contents'), str) and isinstance(inp.get('path'), str):
                        add(inp['path'], inp['contents'], f'{name} line {ln}', ln, 'Write')

# terminal logs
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
    scan_shell(cmd, f'terminal_logs/{os.path.basename(fn)}' + (f' ({tm.group(1)})' if tm else ''), 10**6, cwdm.group(1) if cwdm else None)

json.dump([{k: v for k, v in c.items()} for c in cands], open(REC + '/candidates_writes.json', 'w'), ensure_ascii=False, indent=1)
from collections import Counter
print('candidates', len(cands))
for rel, n in sorted(Counter(c['rel'] for c in cands).items()):
    print(n, rel)
