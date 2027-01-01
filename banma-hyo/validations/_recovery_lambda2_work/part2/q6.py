import re,glob,os
W='/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls'
for f in sorted(glob.glob(W+'/0*_TS.txt')+glob.glob(W+'/0*_Shell.txt')):
    n=int(os.path.basename(f)[:5])
    if n>430: continue
    s=open(f).read()
    for m in re.finditer(r'(\brm\s+-?[a-zA-Z]*\s+[^;&\n]*|\bmv\s+[^;&\n]*|\bcp\s+[^;&\n]*|>\s*/workspace[^;&\n ]*|path:\s*"/workspace[^"]*"|git\s+\w+)',s):
        t=m.group(0)
        if '/workspace' in t or t.startswith('rm') or t.startswith('git'): print(n, t[:140])
print([os.path.basename(x) for x in glob.glob(W+'/0*_Shell.txt')][:10], len(glob.glob(W+'/0*_Shell.txt')))
