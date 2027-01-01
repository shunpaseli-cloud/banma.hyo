t=open('/workspace/banma-hyo/t211_transcript.txt',encoding='utf-8',errors='ignore').read()
import re
for k in ['2-4-9','7-8-9','1-7-10','2-3-10','R2・R3・R4・R6','凍結kitの ≤3歳']:
    i=t.rfind(k); print('==',k,i)
    if i>0: print(t[max(0,i-400):i+400].replace('\\n','\n'))
