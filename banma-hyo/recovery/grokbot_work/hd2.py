import json,hashlib,os
os.makedirs('heredoc',exist_ok=True)
def js_unescape(s):
    out=[];i=0
    mp={'n':'\n','t':'\t','r':'\r','\\':'\\',"'":"'",'"':'"','`':'`'}
    while i<len(s):
        c=s[i]
        if c=='\\' and i+1<len(s):
            n=s[i+1]
            out.append(mp.get(n,n)); i+=2; continue
        out.append(c); i+=1
    return ''.join(out)
L=open('../transcripts/grokbot/helper_finish_position_e6e20e1c.txt').read().split('\n')
for ln in (122,143):
    m=json.loads(L[ln-1])
    for c in m['message']['content']:
        if c.get('type')!='tool_use': continue
        code=c['input'].get('code') or ''
        a=code.find("<<'EOF'\\n")
        b=code.find("\\nEOF", a+8)
        body=js_unescape(code[a+9:b]) + '\n'
        p=f'heredoc/L{ln}.txt'
        open(p,'w').write(body)
        print(p,len(body.encode()),hashlib.sha256(body.encode()).hexdigest(), repr(body[:50]), repr(body[-40:]))
