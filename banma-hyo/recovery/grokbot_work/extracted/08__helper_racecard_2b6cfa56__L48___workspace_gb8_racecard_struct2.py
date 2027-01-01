import re,sys
h=open(sys.argv[1],encoding='utf-8',errors='ignore').read()
blocks=re.split(r'<tr class="tBorder">',h)[1:]
print('blocks',len(blocks))
b=blocks[0]
b=re.sub(r'\n\s*\n','\n',b)
print(b[:9000])
