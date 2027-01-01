import re,html,sys
b=open(sys.argv[1],'rb').read()
print(b[:4])
h=b.decode('utf-16') if b[:2] in (b'\xff\xfe',b'\xfe\xff') else b.decode('utf-8',errors='ignore')
s=re.sub(r'<script.*?</script>|<style.*?</style>','',h,flags=re.S)
t=html.unescape(re.sub(r'<[^>]+>',' ',s))
t=re.sub(r'\s+',' ',t)
i=t.find('レース情報')
print(len(t)); print(t[i:i+int(sys.argv[2]) if len(sys.argv)>2 else i+5000])
