"""Parse official banei racecard PDFs (出走表 run1/run2) into horse rows."""
import re, pdfplumber

ZEN = str.maketrans('０１２３４５６７８９', '0123456789')

def z2h(s):
    return s.translate(ZEN) if s else s

def columns(chars):
    cols = []
    for c in chars:
        if c['text'] != '枠':
            continue
        below = [b for b in chars if b['text'] == '番' and abs(b['x0'] - c['x0']) < 1.5 and 0 < b['top'] - c['top'] < 15]
        if not below:
            continue
        x = c['x0']
        uma = [b for b in chars if b['text'] == '馬' and 20 < b['x0'] - x < 50 and abs(b['top'] - c['top']) < 3]
        if not uma:
            continue
        cols.append(dict(x_waku=x, x_uma=min(u['x0'] for u in uma), header_top=c['top']))
    cols.sort(key=lambda c: c['x_waku'])
    out = []
    for c in cols:
        if not out or c['x_waku'] - out[-1]['x_waku'] > 50:
            out.append(c)
    for i, c in enumerate(out):
        c['left'] = c['x_waku'] - 6
        c['right'] = out[i + 1]['x_waku'] - 6 if i + 1 < len(out) else c['x_waku'] + 420
    return out

def lines_of(chars, tol=2.0):
    lines = []
    for c in sorted(chars, key=lambda c: (c['top'], c['x0'])):
        if lines and abs(c['top'] - lines[-1][0]) <= tol:
            lines[-1][1].append(c)
        else:
            lines.append([c['top'], [c]])
    return [(t, sorted(cs, key=lambda c: c['x0'])) for t, cs in lines]

def txt(cs):
    return ''.join(c['text'] for c in sorted(cs, key=lambda c: c['x0'])).replace('\u3000', '').replace(' ', '')

def parse_racecards(paths, date):
    rows, issues = [], []
    for path in paths:
        pdf = pdfplumber.open(path)
        for pi, page in enumerate(pdf.pages):
            chars = [c for c in page.chars if c['text'].strip()]
            cols = columns(chars)
            if not cols:
                issues.append(f'{path} p{pi}: no columns')
                continue
            for col in cols:
                cc = [c for c in chars if col['left'] <= c['x0'] < col['right'] and c['top'] > col['header_top'] + 20]
                lines = lines_of(cc)
                heads = []
                for li, (t, cs) in enumerate(lines):
                    s = txt(cs)
                    m = re.search(r'第([0-9０-９]{1,2})競走', s)
                    if m:
                        heads.append((li, int(z2h(m.group(1)))))
                for hi, (li, rno) in enumerate(heads):
                    end = heads[hi + 1][0] if hi + 1 < len(heads) else len(lines)
                    block = lines[li:end]
                    parse_block(block, col, date, rno, path, rows, issues)
        pdf.close()
    # dedupe by (race, umaban) keeping first
    seen, out = set(), []
    for r in rows:
        k = (r['race_no'], r['umaban'])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out, issues

def parse_block(block, col, date, rno, path, rows, issues):
    xw, xu = col['x_waku'], col['x_uma']
    info = dict(post_time='', n_heads='')
    for t, cs in block:
        s = txt(cs)
        m = re.search(r'発走時刻([0-9]{1,2})時([0-9]{2})分', s)
        if m and not info['post_time']:
            info['post_time'] = f'{int(m.group(1)):02d}:{m.group(2)}'
        m = re.search(r'\(([0-9０-９]+)頭\)', s)
        if m and not info['n_heads']:
            info['n_heads'] = z2h(m.group(1))
    # anchors: lines with full-width digit umaban in umaban zone and horse name to the right
    anchors = []
    for bi, (t, cs) in enumerate(block):
        ub = [c for c in cs if xu - 6 <= c['x0'] < xu + 14 and c['text'] in '０１２３４５６７８９']
        nm = [c for c in cs if xu + 14 <= c['x0'] < xu + 80]
        if ub and nm:
            anchors.append(bi)
        elif ub and not nm:
            # name may be on adjacent line
            near = []
            for bj in (bi - 1, bi + 1):
                if 0 <= bj < len(block) and abs(block[bj][0] - t) < 6:
                    near += [c for c in block[bj][1] if xu + 14 <= c['x0'] < xu + 80]
            if near:
                anchors.append(bi)
    tops = [block[b][0] for b in anchors]
    for k, bi in enumerate(anchors):
        t0 = tops[k]
        lo = (tops[k - 1] + t0) / 2 if k > 0 else t0 - 10
        hi = (tops[k + 1] + t0) / 2 if k + 1 < len(tops) else t0 + 10
        sel = []
        for t, cs in block:
            if lo <= t < hi:
                sel.extend(cs)
        rows.append(extract(sel, col, date, rno, info, path))

def extract(cs, col, date, rno, info, path):
    xw, xu = col['x_waku'], col['x_uma']
    # relative offsets from umaban header
    def zone(lo, hi):
        return [c for c in cs if xu + lo <= c['x0'] < xu + hi]
    ub = ''.join(z2h(c['text']) for c in sorted(zone(-6, 14), key=lambda c: c['x0']) if z2h(c['text']).isdigit())
    gate_c = [c for c in cs if xw - 4 <= c['x0'] < xw + 10 and c['text'].isdigit()]
    gate = ''.join(c['text'] for c in sorted(gate_c, key=lambda c: c['x0']))
    # name zone: from xu+14 until sled weight (fullwidth digits around xu+89)
    sled_c = [c for c in cs if xu + 70 <= c['x0'] < xu + 112 and c['text'] in '０１２３４５６７８９']
    sled = ''.join(z2h(c['text']) for c in sorted(sled_c, key=lambda c: c['x0']))
    name_hi = (min(c['x0'] for c in sled_c) - 1) if sled_c else xu + 80
    name = txt([c for c in cs if xu + 14 <= c['x0'] < name_hi])
    # jockey between sled and sex
    sex_c = [c for c in cs if xu + 180 <= c['x0'] < xu + 205 and c['text'] in '牡牝セ']
    sex_x = min([c['x0'] for c in sex_c], default=xu + 195)
    jk = [c for c in cs if xu + 108 <= c['x0'] < sex_x - 4]
    jtxt = txt(jk)
    mark = ''.join(c['text'] for c in jk if c['text'] in '☆△')
    jockey = jtxt.replace('☆', '').replace('△', '')
    m = re.match(r'(.*?)((?:黒鹿|栃栗|青鹿|鹿|栗|青|芦|白|粕)?毛)$', jockey)
    coat = ''
    if m:
        jockey, coat = m.group(1), m.group(2)
    sex = ''.join(c['text'] for c in sorted(sex_c, key=lambda c: c['x0']))
    age = ''.join(z2h(c['text']) for c in cs if sex_x + 12 <= c['x0'] < sex_x + 30 and z2h(c['text']).isdigit())
    rid = f"{date.replace('-', '')}-R{rno:02d}"
    return dict(rid=rid, date=date, race_no=rno, post_time=info['post_time'], n_heads=info['n_heads'], gate=gate, umaban=ub,
                horse=name, sled_weight=sled, weight_reduction_mark=mark, jockey=jockey, sex=sex, age=age, coat=coat, source_pdf=str(path))
