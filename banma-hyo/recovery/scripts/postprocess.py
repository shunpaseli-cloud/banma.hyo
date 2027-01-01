#!/usr/bin/env python3
import json, re, os, csv, hashlib, shutil
ROOT='/workspace/banma-hyo'; REC=ROOT+'/recovery'; VERB=REC+'/verbatim'
PREFIX='/home/workdir/banma-hyo/'
log=[]

def clean(text):
    lines=text.split('\n')
    out=[]
    for l in lines:
        if re.match(r'^\[kept\] ', l) or re.match(r'^\[cells\[\d+\]\]\s*$', l) or l.startswith('</cursor_untrusted_data_redacted'):
            continue
        out.append(l)
    return '\n'.join(out)

def rewrite(text):
    return text.replace('/home/workdir/banma-hyo', '/workspace/banma-hyo').replace('/home/workdir/banma-v2-rebuild', '/workspace/banma-v2-rebuild')

def write_new(path, data):
    if isinstance(data, str): data=data.encode()
    base=path; n=0
    while os.path.exists(path):
        if open(path,'rb').read()==data: return path
        n+=1
        d,f=os.path.split(base); stem,ext=os.path.splitext(f)
        path=os.path.join(d, f'{stem}.recovered{"" if n==1 else n}{ext}')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path,'xb') as fh: fh.write(data)
    return path

def overwrite_ours(path, data):
    # only for files this recovery created
    if isinstance(data,str): data=data.encode()
    with open(path,'wb') as fh: fh.write(data)

man=list(csv.DictReader(open(REC+'/MANIFEST.csv')))
fields=list(man[0].keys())
by={r['original_path'][len(PREFIX):]: r for r in man}

# 1. strip wrappers from verbatim + restored copies we wrote
for r in man:
    vp=r['verbatim_path']
    t=open(vp,encoding='utf-8').read()
    c=clean(t)
    if c!=t:
        overwrite_ours(vp,c)
        rp=r['restored_path']
        rt=open(rp,encoding='utf-8').read()
        overwrite_ours(rp, clean(rt))
        log.append(f'cleaned wrapper: {vp}')
    b=open(vp,'rb').read()
    r['bytes']=len(b); r['lines']=b.decode().count('\n'); r['sha256']=hashlib.sha256(b).hexdigest()

# 2. stitch consensus_rain_apply.py
rel='ops/prod/consensus_rain_apply.py'
r=by[rel]
head_tail=open(VERB+'/'+rel,encoding='utf-8').read().split('\n')
frag=clean(open(VERB+'/'+rel+'.lines20-125_fragment',encoding='utf-8').read()).rstrip('\n').split('\n')
mi=[i for i,l in enumerate(head_tail) if 'full output in outputs' in l]
if mi:
    m=mi[0]
    head=head_tail[:m]; tail=head_tail[m+1:]
    # fragment line k (0-based) corresponds to file line 20+k
    # find overlap: last lines of head should equal fragment lines
    def frag_line(fileline): return frag[fileline-20]
    # head covers file lines 1..len(head)
    ok_head = all(head[i]==frag_line(i+1) for i in range(19, len(head)) if 20 <= i+1 <= 125)
    # tail: file total unknown; tail lines correspond to end. find first tail line in fragment
    start_tail=None
    for fl in range(20,126):
        if frag_line(fl)==tail[0] and fl>len(head):
            # verify following
            if all(fl+j-20 < len(frag) and frag_line(fl+j)==tail[j] for j in range(min(3,len(tail)))):
                start_tail=fl; break
    log.append(f'stitch: head lines={len(head)} tail lines={len(tail)} head_matches_frag={ok_head} tail_starts_at_fileline={start_tail}')
    if start_tail:
        mid=[frag_line(fl) for fl in range(len(head)+1, start_tail)]
        stitched='\n'.join(head+mid+tail).rstrip('\n')+'\n'
        # save old partial as version
        write_new(REC+'/versions/'+rel.replace('.py','.partial_cat_with_gap.py'), '\n'.join(head_tail))
        overwrite_ours(VERB+'/'+rel, stitched)
        rp=r['restored_path']
        overwrite_ours(rp, rewrite(stitched))
        gap_after = 125 < start_tail-1 or (start_tail > 126)
        r['status']='full' if start_tail<=126 else 'partial'
        r['note']=f'stitched: cat head (lines 1-{len(head)}) + sed -n 20,125p fragment + cat tail (from line {start_tail}); ' + ('no gap' if start_tail<=126 else f'gap lines 126-{start_tail-1}')
        r['source'] += ' + result line 162 (sed -n 20,125p)'
        b=stitched.encode(); r['bytes']=len(b); r['lines']=stitched.count('\n'); r['sha256']=hashlib.sha256(b).hexdigest()
        # syntax check
        import py_compile
        try:
            py_compile.compile(VERB+'/'+rel, cfile='/tmp/cra.pyc', doraise=True); log.append('stitch compiles OK')
        except Exception as e:
            log.append(f'stitch compile FAIL {e}')

# 3. status fixes
r=by['ops/run_prod_prediction_save.sh']
t=open(r['verbatim_path'],encoding='utf-8').read()
if t.rstrip().endswith('exit $RC') and r['lines'] < 120:
    r['status']='full'; r['note']=f"printed by head -120 but file has only {r['lines']} lines and ends with 'exit $RC' -> complete as of t211 print (before later h_static wiring edits, if any)"
r=by['ops/PUBLISH_PREDICTIONS.md']
r['note']='printed with head -150; ends cleanly at last bullet but later addenda (publish_doc_addendum*.md) were appended afterwards'

# 4. run_shadow_settle.sh from t211 result line 183
lines=open(ROOT+'/t211_transcript.txt').read().split('\n')
def result_text(n):
    m=json.loads(lines[n-1])
    for x in m['message']['content']:
        if x.get('type')=='tool_result': return clean(x['result'])
    return ''
t=result_text(183)
a=t.find('#!/usr/bin/env bash\n# 開催日の夜')
if a>=0:
    c=t[a:].rstrip('\n')+'\n'
    vp=write_new(VERB+'/ops/run_shadow_settle.sh', c)
    target=ROOT+'/ops/run_shadow_settle.sh'
    rp=write_new(target, rewrite(c))
    man.append(dict(original_path=PREFIX+'ops/run_shadow_settle.sh', restored_path=rp, verbatim_path=vp, source='t211(subagent b31151c6) result line 183 (cat run_shadow_settle.sh | head -60)', kind='printed', versions=1, bytes=len(c.encode()), lines=c.count('\n'), status='full', sha256=hashlib.sha256(c.encode()).hexdigest(), note='head -60 not reached; includes consensus_rain_settle + three_way_settle calls'))
    log.append(f'run_shadow_settle -> {rp}')

# earlier versions from saved tool output 630a13ae
s=open(REC+'/transcripts/agent_tools_outputs/630a13ae-aea8-4bcc-a210-0e0b97f42f5e.txt',encoding='utf-8').read()
parts=s.split('\n---\n')
for label, relv in (('run_prod_prediction_save', 'ops/run_prod_prediction_save.sh'), ('SETTLE', 'ops/run_shadow_settle.sh')):
    pass
# find blocks delimited by lines '---'
blocks=re.split(r'^---.*$', s, flags=re.M)
for b in blocks:
    bs=b.strip('\n')
    if bs.startswith('#!/usr/bin/env bash') and '開催日の朝' in bs[:300]:
        p=write_new(REC+'/versions/ops/run_prod_prediction_save.v_early_before_graded_consensus.sh', bs+'\n'); log.append('early run_prod version '+p)
    if bs.startswith('#!/usr/bin/env bash') and '開催日の夜' in bs[:300]:
        p=write_new(REC+'/versions/ops/run_shadow_settle.v_early.sh', bs+'\n'); log.append('early settle version '+p)

# 5. COMMENT_BRIEF + material pack builder surviving in /workspace/comment_brief
cb='/workspace/comment_brief'
if os.path.isdir(cb):
    for f, relc in (('COMMENT_BRIEF.md','ops/comments/COMMENT_BRIEF.md'), ('build_material_pack.final.py','ops/comments/build_material_pack.py')):
        src=os.path.join(cb,f)
        if not os.path.exists(src): continue
        data=open(src,'rb').read()
        vp=write_new(VERB+'/'+relc, data)
        tgt=ROOT+'/'+relc
        existed=os.path.exists(tgt)
        if existed:
            d,fn=os.path.split(tgt); stem,ext=os.path.splitext(fn); tgt=os.path.join(d, stem+'.recovered'+ext)
        rp=write_new(tgt, rewrite(data.decode()))
        man.append(dict(original_path=PREFIX+relc, restored_path=rp, verbatim_path=vp, source=f'surviving copy {src} (not from transcript)', kind='surviving-copy', versions=1, bytes=len(data), lines=data.count(b'\n'), status='full', sha256=hashlib.sha256(data).hexdigest(), note='作業用コピーが /workspace/comment_brief に残っていた。ops/comments の最終版と同一かは未確認'))
        log.append(f'{relc} -> {rp}')
    mp=cb+'/pack_test3/material_pack.md'
    if os.path.exists(mp):
        data=open(mp,'rb').read()
        relc='ops/comments/packs/20270102/material_pack.md'
        vp=write_new(VERB+'/'+relc, data)
        rp=write_new(ROOT+'/'+relc, rewrite(data.decode()))
        man.append(dict(original_path=PREFIX+relc, restored_path=rp, verbatim_path=vp, source=f'surviving copy {mp} (not from transcript)', kind='surviving-copy', versions=1, bytes=len(data), lines=data.count(b'\n'), status='full', sha256=hashlib.sha256(data).hexdigest(), note='pack_test3 は試作。最終パックと同一かは t211 の部分表示と照合'))
        log.append(f'{relc} -> {rp}')
        mj=cb+'/pack_test3/material_pack.json'
        if os.path.exists(mj):
            data=open(mj,'rb').read()
            relc='ops/comments/packs/20270102/material_pack.json'
            vp=write_new(VERB+'/'+relc, data)
            rp=write_new(ROOT+'/'+relc, data)
            man.append(dict(original_path=PREFIX+relc, restored_path=rp, verbatim_path=vp, source=f'surviving copy {mj} (not from transcript)', kind='surviving-copy', versions=1, bytes=len(data), lines=data.count(b'\n'), status='full', sha256=hashlib.sha256(data).hexdigest(), note='pack_test3 は試作'))

with open(REC+'/MANIFEST.csv','w',newline='') as fh:
    w=csv.DictWriter(fh, fieldnames=fields); w.writeheader()
    for r in man: w.writerow(r)
for l in log: print(l)
from collections import Counter
print(Counter(r['status'] for r in man), len(man))
