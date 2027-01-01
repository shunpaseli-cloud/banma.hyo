"""2019〜2021年 成績表PDF（data_scraped/raw/pdf）から、騎手・レース名・条件を座標で読み取る。
既存の data_scraped/scripts/parse_results.py の列境界検出を再利用する（読み取りのみ）。
出力: experiments/phase6/hist_pdf_extra_2019_2021.csv（新規）
"""
import re, sys, glob, os
import pandas as pd
import pdfplumber
sys.path.insert(0, '/home/workdir/banma-v2-rebuild/data_scraped/scripts')
import parse_results as PR

ROOTP = '/home/workdir/banma-v2-rebuild/data_scraped/raw/pdf'

def parse_day(path, date):
    horses, races = [], []
    pdf = pdfplumber.open(path)
    for pi, page in enumerate(pdf.pages):
        if page.rotation:
            continue
        chars = [c for c in page.chars if c['text'].strip()]
        cols = PR.page_columns(chars)
        # header positions of 騎手 / 馬主 within each column
        for col in cols:
            band = [c for c in chars if col['left'] <= c['x0'] < col['right']]
            kj = [c['x0'] for c in band if c['text'] == '騎' and col['x_tai'] + 20 < c['x0'] < col['x_ta']]
            ow = [c['x0'] for c in band if c['text'] == '主' and col['x_tai'] + 60 < c['x0'] < col['x_ta'] + 5]
            col['x_jockey'] = min(kj) if kj else None
            col['x_owner'] = min(ow) if ow else None
        for col in cols:
            cc = [c for c in chars if col['left'] <= c['x0'] < col['right'] and c['top'] > col['header_bottom'] + 1]
            lines = PR.group_lines(cc)
            heads = []
            for li, (t, cs) in enumerate(lines):
                s = PR.text_of(cs)
                m = re.search(r'第([0-9０-９]{1,2})競走', s)
                if m and min(c['x0'] for c in cs if c['text'] == '第') < col['x_uma'] + 5:
                    heads.append((li, int(PR.z2h(m.group(1)))))
            for hi, (li, rno) in enumerate(heads):
                end = heads[hi + 1][0] if hi + 1 < len(heads) else len(lines)
                block(lines[li:end], col, date, rno, horses, races)
    pdf.close()
    return horses, races

def block(blk, col, date, rno, horses, races):
    rid = f"{date.replace('-', '')}-R{rno:02d}"
    stop = len(blk)
    for bi, (t, cs) in enumerate(blk):
        s = PR.text_of(cs)
        if '払戻金' in s[:6] or '取り止め' in s or '的中票数' in s or '総売得票数' in s:
            stop = bi
            break
    body = blk[:stop]
    # race name: chars on the line just below 第N競走, left of 200m
    name = ''
    cond = ''
    for bi, (t, cs) in enumerate(body[:4]):
        s = PR.text_of(cs)
        if '第' in s and '競走' in s:
            if bi + 1 < len(body):
                nx = body[bi + 1][1]
                nm = [c for c in nx if c['x0'] < col['x_ta'] - 60 and not (c['text'] in 'm()') ]
                # drop distance '200m' and weather part: cut at first '(' or at '200m'
                txt = ''.join(c['text'] for c in sorted(nm, key=lambda c: c['x0']))
                name = txt
            break
    for bi, (t, cs) in enumerate(body[:6]):
        s = PR.text_of(cs)
        if '帯.' in s:
            cond = s
            break
    races.append(dict(rid=rid, date=date, race_no=rno, race_name_raw=name, cond_raw=cond))
    xt = col['x_tai']
    rows, cand = [], []
    for bi, (t, cs) in enumerate(body):
        bw = [c for c in cs if xt - 4 <= c['x0'] < xt + 24 and PR.z2h(c['text']).isdigit()]
        xu = col['x_uma']
        b_gu = (col['x_waku'] + xu) / 2 + 2.0
        b_un = xu + (col['x_sei'] - xu) * 0.06
        ub = [c for c in cs if b_gu <= c['x0'] < b_un and PR.z2h(c['text']).isdigit()]
        near = []
        for bj in range(max(0, bi - 1), min(len(body), bi + 2)):
            near.extend(body[bj][1])
        nm = [c for c in near if b_un <= c['x0'] < col['x_sei'] - 6 and not PR.z2h(c['text']).isdigit() and c['text'] not in '円,，']
        if bi >= 2 and '賞金' not in PR.text_of(cs) and '帯.' not in PR.text_of(cs):
            if len(bw) >= 3:
                rows.append(bi)
            elif ub and nm:
                cand.append(bi)
    for bi in cand:
        t = body[bi][0]
        if all(abs(t - body[b][0]) > 6 for b in rows):
            rows.append(bi)
    rows.sort()
    pitch = (body[rows[-1]][0] - body[rows[0]][0]) / (len(rows) - 1) if len(rows) >= 2 else None
    xj = col.get('x_jockey'); xo = col.get('x_owner')
    for k, bi in enumerate(rows):
        top_k = body[bi][0]
        half = (pitch / 2) if pitch else 5.5
        lo = (body[rows[k - 1]][0] + top_k) / 2 if k > 0 else top_k - half
        hi = (body[rows[k + 1]][0] + top_k) / 2 if k + 1 < len(rows) else top_k + half
        sel = []
        for bj, (t, cs) in enumerate(body):
            if lo <= t < hi and bj >= 2:
                sel.extend(cs)
        h = PR.extract_horse(sel, col)
        if not h['horse'] or '円' in h['horse'] or not (h['umaban'] or h['gate']):
            continue
        if xj is not None and xo is not None:
            jz = [c for c in sel if xj - 14 <= c['x0'] < xo - 14]
            jk = PR.text_of(jz)
        else:
            jk = ''
        horses.append(dict(rid=rid, date=date, umaban=h['umaban'], horse=h['horse'], jockey_raw=jk,
                           x_jockey=xj, x_owner=xo))

if __name__ == '__main__':
    H, R = [], []
    days = sorted(d for d in os.listdir(ROOTP) if d[:4] in ('2019', '2020', '2021'))
    for d in days:
        p = os.path.join(ROOTP, d, 'res2.pdf')
        if not os.path.exists(p):
            print('missing', d); continue
        h, r = parse_day(p, d)
        H += h; R += r
    H = pd.DataFrame(H); R = pd.DataFrame(R)
    out = '/home/workdir/banma-v2-rebuild/experiments/phase6/'
    H.to_csv(out + 'hist_pdf_extra_horses_2019_2021_v2.csv', index=False, encoding='utf-8-sig')
    R.to_csv(out + 'hist_pdf_extra_races_2019_2021_v2.csv', index=False, encoding='utf-8-sig')
    print(len(days), len(H), len(R))
