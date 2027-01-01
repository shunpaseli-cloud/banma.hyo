import json,os,re,shutil,py_compile,glob,collections
W='/workspace/banma-v2-rebuild/_recover_work/'
S=W+'stage2/'
S3=W+'stage3/'
log=[]
for rel in ['experiments/p5y_peek2.py','experiments/phase5_young_rules2.py','experiments/phase5_young_rules3.py','experiments/phase5_young_rules4.py','experiments/phase5_young_rules5.py','experiments/train_phase5_age2.py','experiments/train_phase5_nk.py']:
    src=S3+rel
    if os.path.exists(src):
        os.makedirs(os.path.dirname(S+rel),exist_ok=True)
        shutil.copyfile(src,S+rel); log.append(('derived',rel,os.path.getsize(src)))
ev=json.load(open(W+'events.json'))
draft=None
for e in ev:
    if e['op']=='heredoc' and '/tmp/graded_readme_draft.md' in e['prefix']:
        draft=e['body']
gp=S+'experiments/frozen_candidate_graded/README.md'
app=open(gp,encoding='utf-8').read()
if draft and not app.startswith('# 重賞用候補'):
    open(gp,'w',encoding='utf-8').write(draft+app); log.append(('graded readme',len(draft),len(app)))
src=S+'experiments/rebuild_features.py'
dst=S+'share_for_lambda/phase5_rebuild/rebuild_features_v2.py'
shutil.copyfile(src,dst); log.append(('v2 copy', os.path.getsize(dst)))
p=S+'share_for_lambda/daily_20270102/README.md'
t=open(p,encoding='utf-8').read()
old='元は `experiments/outputs/forward_pred_20270102.csv`'
if old in t:
    t=t.replace(old,'全115頭。元は `experiments/outputs/forward_predictions_all.csv`',1)
    open(p,'w',encoding='utf-8').write(t); log.append(('daily readme sed',))
pr=json.load(open(W+'posresults.json'))
cands=[]
for k,v in pr.items():
    for rr in v:
        s=rr['result']
        if '===== BRIEF.md' in s:
            i=s.find('===== BRIEF.md')
            j=s.find('\n',i)+1
            k2=s.find('===== USER_CONTEXT.md', j)
            if k2>0:
                cands.append((k, rr['started_at'], s[j:k2], s[k2:]))
for c in cands:
    print('BRIEF cand', c[0], c[1], len(c[2].encode()), len(c[3].encode()), 'omitted' in c[2])
if cands:
    brief=cands[0][2].rstrip('\n')+'\n'
    open(S+'BRIEF.md','w',encoding='utf-8').write(brief)
for x in log: print(x)
