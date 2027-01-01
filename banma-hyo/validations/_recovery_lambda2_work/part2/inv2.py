import os,re,glob,sys
W='/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls'
pat=sys.argv[1]
for f in sorted(glob.glob(W+'/*_TS.txt')+glob.glob(W+'/*_Shell.txt')):
    s=open(f).read()
    if not re.search(pat,s): continue
    names=sorted(set(re.findall(r'[A-Za-z0-9_]+\.(?:py|mjs|sh)\b',s)))
    wf=len(re.findall(r'writeFile',s))
    print(os.path.basename(f)[:11], len(s), 'wf',wf, ','.join(names)[:150])
