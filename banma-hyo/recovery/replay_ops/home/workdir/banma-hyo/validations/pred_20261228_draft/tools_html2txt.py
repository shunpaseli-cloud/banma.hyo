import re, html, sys
for f in sys.argv[1:]:
    t = open(f, encoding='utf-8', errors='ignore').read()
    s = re.sub(r'<script.*?</script>', '', t, flags=re.S)
    s = re.sub(r'<style.*?</style>', '', s, flags=re.S)
    s = re.sub(r'<[^>]+>', ' ', s)
    s = html.unescape(s)
    s = re.sub(r'[ \t\r\u3000]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    open(f.rsplit('.', 1)[0] + '.txt', 'w').write(s)
