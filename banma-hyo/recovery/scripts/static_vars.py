import re
from jsparse import P

def scan_literal_at(code, i):
    """Parse string/template literal starting at i (after optional String.raw). Returns (value, end, raw) or None."""
    raw = False
    m = re.match(r'\s*String\.raw\s*', code[i:])
    if m:
        raw = True; i += m.end()
    while i < len(code) and code[i] in ' \t\r\n': i += 1
    if i >= len(code) or code[i] not in '`$\'"'[:3]: return None
    q = code[i]
    p = P(code, {})
    p.i = i
    try:
        if q == '`':
            if raw:
                # read raw template: backslashes literal, ${} kept verbatim
                j = i + 1; out = []
                while j < len(code):
                    c = code[j]
                    if c == '\\' and j + 1 < len(code):
                        out.append(c); out.append(code[j+1]); j += 2; continue
                    if c == '`':
                        return ''.join(out), j + 1, True
                    out.append(c); j += 1
                return None
            v, u = p.template()
            return v, p.i, False
        else:
            v = p.string(q)
            return v, p.i, False
    except Exception:
        return None

def literal_assignments(code):
    """Return dict name -> literal value for `const x = <literal>` assignments (last wins)."""
    out = {}
    for m in re.finditer(r'\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?=String\.raw|[\'\"`])', code):
        r = scan_literal_at(code, m.end())
        if r and '${' not in r[0]:
            out[m.group(1)] = r[0]
    return out

def static_writefiles(code):
    """writeFile calls whose contents is a literal or a variable assigned a literal in the same cell."""
    lits = literal_assignments(code)
    res = []
    for m in re.finditer(r'\bwriteFile\s*\(\s*\{', code):
        seg = code[m.end(): m.end() + 400]
        pm = re.search(r'path\s*:\s*', seg)
        cm = re.search(r'contents\s*:\s*', seg)
        if not pm or not cm: continue
        pr = scan_literal_at(seg, pm.end())
        path = pr[0] if pr else None
        if path is None:
            vm_ = re.match(r'([A-Za-z_$][\w$]*)', seg[pm.end():])
            path = ('$' + vm_.group(1)) if vm_ else None
        cr = scan_literal_at(seg, cm.end())
        if cr:
            res.append((path, cr[0]))
        else:
            vm_ = re.match(r'([A-Za-z_$][\w$]*)\s*[,}]', seg[cm.end():])
            if vm_ and vm_.group(1) in lits:
                res.append((path, lits[vm_.group(1)]))
    return res
