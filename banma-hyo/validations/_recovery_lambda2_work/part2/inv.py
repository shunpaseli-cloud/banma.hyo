import os,re,glob
W='/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls'
for f in sorted(glob.glob(W+'/*_TS.txt')+glob.glob(W+'/*_Shell.txt')):
    s=open(f).read()
    if not re.search(r'baseline_backfill_2019_2022_lambda2|moisture_backfill_2019_2022_lambda2',s): continue
    names=sorted(set(re.findall(r'[A-Za-z0-9_]+\.(?:py|mjs)\b',s)))
    wf=len(re.findall(r'writeFile',s)); sed=len(re.findall(r'sed -i|\.replace\(|open\([^)]*,.w.\)\.write',s))
    print(os.path.basename(f)[:11], len(s), 'wf',wf,'ed',sed, ','.join(names)[:160])
