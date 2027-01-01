"""Parse official banei result PDFs (成績表 res2) into horse rows and race rows.
Column boundaries are derived from each page's header characters (着順/枠番/馬番/性齢/馬体重/タイム)."""
import re, pdfplumber

ZEN = str.maketrans('０１２３４５６７８９', '0123456789')

def z2h(s):
    return s.translate(ZEN) if s else s

def decirc(s):
    out = ''
    for ch in s:
        o = ord(ch)
        if 0x2460 <= o <= 0x2473:
            out += str(o - 0x2460 + 1)
        elif 0x3251 <= o <= 0x325F:
            out += str(o - 0x3251 + 21)
        else:
            out += z2h(ch)
    return out

def page_columns(chars):
    cols = []
    for j in [c for c in chars if c['text'] == '順']:
        above = [c for c in chars if c['text'] == '着' and abs(c['x0'] - j['x0']) < 1.5 and 0 < j['top'] - c['top'] < 20]
        if not above:
            continue
        x_jun = j['x0']
        band = [c for c in chars if abs(c['top'] - j['top']) < 3 or abs(c['top'] - above[0]['top']) < 3]
        def find(txt, lo, hi):
            cands = [c for c in band if c['text'] == txt and lo < c['x0'] - x_jun < hi]
            return min(cands, key=lambda c: c['x0']) if cands else None
        waku = find('枠', 3, 40)
        uma = find('馬', 12, 60)
        sei = find('性', 80, 220)
        tai = find('体', 90, 240)
        ta = [c for c in chars if c['text'] == 'タ' and 200 < c['x0'] - x_jun < 520 and abs(c['top'] - j['top']) < 12]
        ta = min(ta, key=lambda c: c['x0']) if ta else None
        if not (waku and uma and sei and tai and ta):
            continue
        cols.append(dict(x_jun=x_jun, x_waku=waku['x0'], x_uma=uma['x0'], x_sei=sei['x0'], x_tai=tai['x0'], x_ta=ta['x0'],
                         header_bottom=max(c['bottom'] for c in chars if c['text'] in '重量' and abs(c['x0'] - tai['x0']) < 60 and c['top'] < j['top'] + 15 and c['top'] > above[0]['top'] - 5)))
    cols.sort(key=lambda c: c['x_jun'])
    out = []
    for c in cols:
        if not out or c['x_jun'] - out[-1]['x_jun'] > 50:
            out.append(c)
    for i, c in enumerate(out):
        c['left'] = c['x_jun'] - 8
        c['right'] = out[i + 1]['x_jun'] - 8 if i + 1 < len(out) else c['x_ta'] + 60
    return out

def group_lines(chars, tol=2.0):
    lines = []
    for c in sorted(chars, key=lambda c: (c['top'], c['x0'])):
        if lines and abs(c['top'] - lines[-1][0]) <= tol:
            lines[-1][1].append(c)
        else:
            lines.append([c['top'], [c]])
    return [(t, sorted(cs, key=lambda c: c['x0'])) for t, cs in lines]

def text_of(cs):
    return ''.join(c['text'] for c in sorted(cs, key=lambda c: c['x0'])).replace('\u3000', '').replace(' ', '')

def parse_pdf(path, date):
    horses, races, issues = [], [], []
    pdf = pdfplumber.open(path)
    for pi, page in enumerate(pdf.pages):
        if page.rotation:
            issues.append(f'{path} p{pi}: rotated page {page.rotation}, skipped')
            continue
        chars = [c for c in page.chars if c['text'].strip()]
        cols = page_columns(chars)
        if not cols:
            issues.append(f'{path} p{pi}: no columns')
            continue
        for col in cols:
            cc = [c for c in chars if col['left'] <= c['x0'] < col['right'] and c['top'] > col['header_bottom'] + 1]
            lines = group_lines(cc)
            heads = []
            for li, (t, cs) in enumerate(lines):
                s = text_of(cs)
                m = re.search(r'第([0-9０-９]{1,2})競走', s)
                if m and min(c['x0'] for c in cs if c['text'] == '第') < col['x_uma'] + 5:
                    heads.append((li, int(z2h(m.group(1)))))
            for hi, (li, rno) in enumerate(heads):
                end = heads[hi + 1][0] if hi + 1 < len(heads) else len(lines)
                parse_block(lines[li:end], col, date, rno, str(path), pi, horses, races, issues)
    pdf.close()
    return horses, races, issues

def parse_block(block, col, date, rno, path, pi, horses, races, issues):
    rid = f"{date.replace('-', '')}-R{rno:02d}"
    info = dict(rid=rid, date=date, race_no=rno, race_status='', post_time='', weather='', moisture_pct_postrace='',
                n_listed=None, trifecta_combos='', trifecta_yen_per_100='', source_pdf=path, page=pi)
    stop = len(block)
    for bi, (t, cs) in enumerate(block):
        s = text_of(cs)
        if '払戻金' in s[:6] or '取り止め' in s or '的中票数' in s or '総売得票数' in s:
            stop = bi
            break
    body = block[:stop]
    pay = block[stop:]
    if any('取り止め' in text_of(cs) for t, cs in block):
        info['race_status'] = 'cancelled'
    for bi, (t, cs) in enumerate(body):
        s = text_of(cs)
        m = re.search(r'([0-9]{1,2})時([0-9]{2})分', s)
        if m and not info['post_time'] and '発走' in s:
            info['post_time'] = f'{int(m.group(1)):02d}:{m.group(2)}'
        m = re.search(r'\(([^()]*?)水分([0-9.]+)%?\)', s)
        if m:
            info['weather'] = m.group(1)
            info['moisture_pct_postrace'] = m.group(2)
    # trifecta: lines containing 三連単 (payout line) - may contain several combos
    combos, pays = [], []
    for k, (t, cs) in enumerate(pay):
        s = text_of(cs)
        if '三連単' not in s:
            continue
        # payout line has 円; the ticket-count line below has label 三連単 at left but no 円
        if '円' not in s:
            continue
        seg = s[s.index('三連単') + 3:]
        # stop at next bet type label if any
        for lab in ['三連複', '単勝', '複勝']:
            if lab in seg:
                seg = seg[:seg.index(lab)]
        for m in re.finditer(r'([①-⑳㉑-㉟](?:－[①-⑳㉑-㉟]){2})\s*([0-9][0-9,]*)円', seg):
            combos.append(decirc(m.group(1)).replace('－', '-'))
            pays.append(m.group(2).replace(',', ''))
    info['trifecta_combos'] = ';'.join(combos)
    info['trifecta_yen_per_100'] = ';'.join(pays)
    # horse rows: anchor lines have >=3 digits in the body-weight zone
    xt = col['x_tai']
    rows = []
    cand = []
    for bi, (t, cs) in enumerate(body):
        bw = [c for c in cs if xt - 4 <= c['x0'] < xt + 24 and z2h(c['text']).isdigit()]
        # umaban digits (umaban column) also anchor rows, so excluded horses without body weight are kept
        xu = col['x_uma']
        b_gu = (col['x_waku'] + xu) / 2 + 2.0
        b_un = xu + (col['x_sei'] - xu) * 0.06
        ub = [c for c in cs if b_gu <= c['x0'] < b_un and z2h(c['text']).isdigit()]
        near = []
        for bj in range(max(0, bi - 1), min(len(body), bi + 2)):
            near.extend(body[bj][1])
        nm = [c for c in near if b_un <= c['x0'] < col['x_sei'] - 6 and not z2h(c['text']).isdigit() and c['text'] not in '円,，']
        if bi >= 2 and '賞金' not in text_of(cs) and '帯.' not in text_of(cs):
            if len(bw) >= 3:
                rows.append(bi)
            elif ub and nm:
                cand.append(bi)
    # add umaban-anchored rows (e.g. excluded horses with body weight 0) only if not adjacent to a weight-anchored row
    for bi in cand:
        t = body[bi][0]
        if all(abs(t - body[b][0]) > 6 for b in rows):
            rows.append(bi)
    rows.sort()
    horses_here = []
    pitch = None
    if len(rows) >= 2:
        pitch = (body[rows[-1]][0] - body[rows[0]][0]) / (len(rows) - 1)
    for k, bi in enumerate(rows):
        top_k = body[bi][0]
        half = (pitch / 2) if pitch else 5.5
        lo = (body[rows[k - 1]][0] + top_k) / 2 if k > 0 else top_k - half
        hi = (body[rows[k + 1]][0] + top_k) / 2 if k + 1 < len(rows) else top_k + half
        sel = []
        for bj, (t, cs) in enumerate(body):
            if lo <= t < hi and bj >= 2:
                sel.extend(cs)
        horses_here.append(extract_horse(sel, col))
    # non-finishers without body weight? keep count
    kept = []
    for h in horses_here:
        if not h['horse'] or '円' in h['horse'] or not (h['umaban'] or h['gate']):
            issues.append(f"{rid}: dropped row {h}")
            continue
        kept.append(h)
    horses_here = kept
    info['n_listed'] = len(horses_here)
    for h in horses_here:
        h.update(rid=rid, date=date, race_no=rno, source_pdf=path)
        horses.append(h)
    races.append(info)

def extract_horse(cs, col):
    xj, xw, xu, xs, xt, xa = col['x_jun'], col['x_waku'], col['x_uma'], col['x_sei'], col['x_tai'], col['x_ta']
    b_fg = (xj + xw) / 2 + 2.0
    b_gu = (xw + xu) / 2 + 2.0
    b_un = xu + (xs - xu) * 0.06
    b_ns = xs - 6
    b_sa = xt - 2  # two-digit ages sit just left of body weight; xt-9 leaked the tens/ones digit
    b_bs = xt + 19  # 4-digit sled weights (e.g. 1000) start near xt+22; xt+24 absorbed their first digit
    # sled weight zone: between body weight and jockey; jockey header unknown -> use fraction
    b_sj = xt + 24 + (xa - xt) * 0.12
    b_jt = xa - 12
    def zone(lo, hi):
        return [c for c in cs if lo <= c['x0'] < hi]
    def digits(lo, hi):
        return ''.join(z2h(c['text']) for c in sorted(zone(lo, hi), key=lambda c: c['x0']) if z2h(c['text']).isdigit())
    fin_zone = zone(col['left'], b_fg)
    finish = ''.join(z2h(c['text']) for c in sorted(fin_zone, key=lambda c: c['x0']) if z2h(c['text']).isdigit())
    marks = ''.join(c['text'] for c in fin_zone if not z2h(c['text']).isdigit())
    gate = digits(b_fg, b_gu)
    umaban = digits(b_gu, b_un)
    name = text_of(zone(b_un, b_ns))
    sexage = zone(b_ns, b_sa)
    sex = ''.join(c['text'] for c in sorted(sexage, key=lambda c: c['x0']) if c['text'] in '牡牝セソング')
    age = ''.join(z2h(c['text']) for c in sexage if z2h(c['text']).isdigit())
    bw = digits(b_sa, b_bs)
    sled_zone = zone(b_bs, b_sj)
    sled = ''.join(z2h(c['text']) for c in sled_zone if z2h(c['text']).isdigit())
    sled_mark = ''.join(c['text'] for c in sled_zone if c['text'] in '☆△★')
    ttxt = text_of(zone(b_jt, col['right']))
    return dict(finish_raw=finish, status_mark=marks, gate=gate, umaban=umaban, horse=name, sex=sex, age=age,
                body_weight=bw, sled_weight=sled, sled_mark=sled_mark, time_raw=ttxt)
