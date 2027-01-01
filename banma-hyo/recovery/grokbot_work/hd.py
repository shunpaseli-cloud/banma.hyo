import json,hashlib,os
os.makedirs('heredoc',exist_ok=True)
L=open('../transcripts/grokbot/helper_finish_position_e6e20e1c.txt').read().split('\n')
for ln in (122,143):
    m=json.loads(L[ln-1])
    for c in m['message']['content']:
        if c.get('type')!='tool_use': continue
        code=c['input'].get('code') or ''
        idx=0;k=0
        while True:
            a=code.find("<<'EOF'\n", idx)
            if a<0: break
            b=code.find("\nEOF", a+8)
            body=code[a+8:b+1]
            k+=1
            p=f'heredoc/L{ln}_{k}.txt'
            open(p,'w').write(body)
            print(p,len(body.encode()),hashlib.sha256(body.encode()).hexdigest(), repr(body[:60]), repr(code[b:b+60]))
            idx=b+4
