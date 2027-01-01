import json,sys,subprocess,os
for spec in sys.argv[1:]:
    sid,n=spec.split(':')
    fn=f'transcripts/main_lambda/subagents/{sid}.txt'
    c=subprocess.run(['python3','scripts/shell_of.py',fn,n],capture_output=True,text=True).stdout
    print(f'\n################ {sid} {n}\n'+c[:int(os.environ.get("MAXC","3500"))])
