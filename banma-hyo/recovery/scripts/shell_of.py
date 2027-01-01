import json,sys
fn,n=sys.argv[1],int(sys.argv[2])
lines=open(fn,errors='replace').read().split('\n')
m=json.loads(lines[n-1])
for x in m['message']['content']:
    if x.get('type')=='tool_use':
        inp=x['input']
        if isinstance(inp.get('command'),str): print(inp['command'])
        else: print(inp.get('code',''))
