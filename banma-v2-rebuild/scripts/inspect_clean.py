import lzma, json, collections
p='/workspace/banma_official_pdf_audit_2023_onward/attachment_delivery/clean_results_2023_onward.json.xz'
d=json.load(lzma.open(p))
print(type(d), (list(d.keys())[:20] if isinstance(d,dict) else len(d)))
def show(x,depth=0):
    if isinstance(x,dict):
        for k,v in list(x.items())[:40]:
            s=repr(v)
            print('  '*depth+str(k), ':', s[:200])
    elif isinstance(x,list):
        print('  '*depth+'list', len(x)); show(x[0],depth+1) if x else None
if isinstance(d,dict):
    for k in list(d.keys())[:6]:
        print('== key',k); v=d[k]; show(v if not isinstance(v,list) else v[0]) ; 
        if isinstance(v,list): print('len',len(v))
else:
    show(d[0])
