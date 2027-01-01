#!/usr/bin/env python3
"""Place one recovered file without overwriting. usage: place_one.py SRC ORIG_REL SUFFIX SOURCE KIND STATUS NOTE
SUFFIX '' = original name if absent else '.recovered'. Verbatim copy kept under recovery/verbatim/."""
import sys, os, hashlib, csv, shutil
SRC, REL, SUFFIX, SOURCE, KIND, STATUS, NOTE = sys.argv[1:8]
ROOT='/workspace/banma-hyo'
orig='/home/workdir/banma-hyo/'+REL
target=os.path.join(ROOT, REL)
if SUFFIX:
    dest=target+SUFFIX
elif os.path.exists(target):
    dest=target+'.recovered'
else:
    dest=target
if os.path.exists(dest):
    print('EXISTS, not overwriting:', dest); sys.exit(2)
verb=os.path.join(ROOT,'recovery/verbatim',REL)
if os.path.exists(verb):
    if open(verb,'rb').read()!=open(SRC,'rb').read():
        verb=verb+'.v2'
        n=2
        while os.path.exists(verb):
            n+=1; verb=os.path.join(ROOT,'recovery/verbatim',REL)+f'.v{n}'
        os.makedirs(os.path.dirname(verb),exist_ok=True); shutil.copyfile(SRC,verb)
else:
    os.makedirs(os.path.dirname(verb),exist_ok=True); shutil.copyfile(SRC,verb)
data=open(SRC,'rb').read()
if dest.endswith(('.py','.sh','.md','.json','.mjs','.txt','.csv')) or '.recovered' in os.path.basename(dest):
    try:
        txt=data.decode('utf-8')
        txt=txt.replace('/home/workdir/','/workspace/')
        data=txt.encode('utf-8')
    except UnicodeDecodeError:
        pass
os.makedirs(os.path.dirname(dest),exist_ok=True)
with open(dest,'xb') as f: f.write(data)
lines=data.count(b'\n')+(0 if data.endswith(b'\n') or not data else 1)
row=[orig,dest,verb,SOURCE,KIND,1,len(data),lines,STATUS,hashlib.sha256(data).hexdigest(),NOTE+ ('; 復元コピー内の /home/workdir を /workspace に置換' if b'/workspace/' in data and b'/home/workdir' not in data else '')]
with open(os.path.join(ROOT,'recovery/MANIFEST.csv'),'a',newline='') as f:
    csv.writer(f).writerow(row)
print('placed', dest, len(data), 'verbatim', verb)
