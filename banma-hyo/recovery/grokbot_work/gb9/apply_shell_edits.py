#!/usr/bin/env python3
"""GB-9: apply later shell-side edits (recorded literally in the transcripts) to staged files,
extract heredoc-written scripts, and place restored files without overwriting."""
import hashlib, json, os, re, shutil, sys
W='/workspace/banma-hyo/recovery/grokbot_work/gb9'
ST=W+'/stage'
T='/workspace/banma-hyo/recovery/transcripts/grokbot/'
def sha(b): return hashlib.sha256(b).hexdigest()
def rd(p): return open(p,encoding='utf-8').read()
notes=[]

# --- h2 preregistration: sed -i replaced __TS__ with the recorded time (L24 result: 2027-01-01 13:07:13 JST, sha a4a9a269...) ---
p=ST+'/helper_h2_penalty_shadow_66203750___home_workdir_banma-hyo_validations_h2_penalty_frozen_20270101_grokbot_preregistration.md'
s=rd(p); assert '__TS__' not in s  # already replaced on the first run of this script
s=s.replace('__TS__','2027-01-01 13:07:13 JST')
open(p,'w',encoding='utf-8').write(s)
h=sha(s.encode()); notes.append(('preregistration.md (final, __TS__ replaced by recorded sed at L24)', h, 'matches recorded sha a4a9a269...' if h=='a4a9a269bcffc6b1a391aa6d39db455644c4a7a1cd824d86a480147d188f0413' else 'MISMATCH'))

# --- h2 eval_once.py patched at L32 by a python heredoc with three literal replaces ---
p=ST+'/helper_h2_penalty_shadow_66203750___home_workdir_banma-hyo_validations_h2_penalty_frozen_20270101_grokbot_eval_once.py'
s=rd(p)
reps=[("assert not os.path.exists(LOCK), '前向き評価は実行済み。やり直し禁止。'","assert not (os.path.exists(LOCK) and '完了' in open(LOCK).read()) and not os.path.exists(OUT+'forward_summary.csv'), '前向き評価は実行済み。やり直し禁止。'"),
      ("open(LOCK,'w').write(","open(LOCK,'a').write("),
      ("race_date[fw].max()=='2026-12-21'","max(race_date[fw].tolist())=='2026-12-21'")]
for a,b in reps:
    n=s.count(a); notes.append(('eval_once.py replace count', a[:40], n)); s=s.replace(a,b)
open(p,'w',encoding='utf-8').write(s)

# --- finish position: heredoc scripts (working copies survive in /workspace/finish_pos_gb5) ---
def heredoc(fname, line, marker_cmd):
    lines=open(T+fname,encoding='utf-8').read().split('\n')
    m=json.loads(lines[line-1])
    for c in m['message']['content']:
        if c['type']=='tool_use':
            code=c['input'].get('code') or ''
            i=code.index(marker_cmd)+len(marker_cmd)
            j=code.index('EOF', i)
            body=code[i:j]
            if '\\n' in body and '\n' not in body: body=body.replace('\\n','\n')
            return body
    raise SystemExit('no heredoc')
for line, marker, name in [(122, "cat > step3.py <<'EOF'", 'step3.py'), (143, "cat > /workspace/finish_pos_gb5/write_report.py <<'EOF'", 'write_report.py')]:
    body=heredoc('helper_finish_position_e6e20e1c.txt', line, marker)
    surv=rd('/workspace/finish_pos_gb5/'+name)
    open(ST+'/finish_'+name,'w',encoding='utf-8').write(body)
    notes.append((name, 'heredoc sha', sha(body.encode()), 'surviving sha', sha(surv.encode()), body==surv))
for n in notes: print(n)
