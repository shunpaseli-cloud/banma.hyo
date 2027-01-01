import re,glob,os
W='/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls'
for n in [1,5,7,15,16,17,49,58,75,78,113,114,115,116]:
    f=glob.glob(f'{W}/{n:05d}_*.txt'); f=[x for x in f if 'result' not in x]
    if not f: continue
    s=open(f[0]).read(); res=glob.glob(f'{W}/{n:05d}_result.txt'); ts=open(res[0]).readline().strip() if res else ''
    wp=re.findall(r'path:\s*([^,]{0,90})',s)[:4]
    print(n, os.path.basename(f[0]), ts, len(s), '| paths:', wp, '|', s[:160].replace('\n',' '))
