import sys,subprocess,os,hashlib,glob
# usage: apply_cell.py SID LINE  : extract python heredocs from cell and run in replay_ops sandbox; also run patch scripts written by writeFile if executed
ROOT='/workspace/banma-hyo/recovery'
sid,n=sys.argv[1],sys.argv[2]
fn=f'{ROOT}/transcripts/main_lambda/subagents/{sid}.txt'
pre=f'{ROOT}/patches/ap_{sid}_{n}_'
for f in glob.glob(pre+'*.py'): os.remove(f)
subprocess.run(['node',ROOT+'/scripts/py_from_cell.mjs',fn,n,pre],capture_output=True)
S=ROOT+'/replay_ops/home/workdir/banma-hyo'
targets=['ops/prod/settle.py','ops/run_prod_prediction_save.sh','ops/run_shadow_settle.sh','ops/prod/three_way_settle.py','ops/prod/graded_p4_apply.py']
def snap(): return {t:(hashlib.sha256(open(S+'/'+t,'rb').read()).hexdigest()[:8], os.path.getsize(S+'/'+t)) if os.path.exists(S+'/'+t) else None for t in targets}
b=snap()
files=sorted(glob.glob(pre+'*.py'))
extra=sys.argv[3:]
for f in files+extra:
    p=subprocess.run(['python3',ROOT+'/scripts/sandbox_runner.py',ROOT+'/replay_ops',f],capture_output=True,text=True)
    print('  run',os.path.basename(f),'rc',p.returncode, (p.stderr.strip().split('\n')[-1] if p.returncode else '')[:200])
a=snap()
for t in targets:
    if a[t]!=b[t]: print('  changed',t,b[t],'->',a[t])
if not files and not extra: print('  no python heredoc')
