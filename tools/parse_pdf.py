"""Parse the exam PDF into structured questions.

Correct answers are marked in the source by a short filled underline drawn
beneath the option letter. Formula-heavy options (MathType) are exported as
cropped PNGs because their text layer is unusable.
"""
import html, json, os, re, sys
from collections import Counter
import pymupdf

PDF, OUT_JSON, IMG_DIR = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(IMG_DIR, exist_ok=True)
doc = pymupdf.open(PDF)

SYMBOL = {0xf0e5: '∑', 0xf062: 'β', 0xf03d: '=', 0xf02d: '−', 0xf0b4: '×', 0xf0a5: '∞',
          0xf0b8: '÷', 0xf028: '(', 0xf029: ')', 0xf02b: '+', 0xf053: 'Σ', 0xf050: 'Π', 0xf0b1: '±'}
HEAVY_CHARS = {0xf0e5, 0xf0e6, 0xf0e7, 0xf0e8, 0xf0f6, 0xf0f7, 0xf0f8}

Q_RE = re.compile(r'^C[âa]u\s*(\d+)\s*[`\.]?\s*\(?\s*(G\d\s*\|\s*CLO[\d\.]+)?\s*\|?\)?\s*\.?\s*')
CH_RE = re.compile(r'^Ch[ưu][ơo]ng\s*(\d+)\s*\.?\s*(.*)$', re.I)


def is_under(d):
    r = d['rect']
    return d.get('fill') == (0.0, 0.0, 0.0) and r.height < 1.5 and 3 < r.width < 16


def is_ink(d):
    """Drawing that belongs to a formula: stroked fraction bars or filled glyph paths
    (radicals, big brackets). Thin filled rects are text underlines / rules."""
    r = d['rect']
    if d.get('fill') is None and d.get('color') is not None:
        return r.width < 300
    if d.get('fill') == (0.0, 0.0, 0.0):
        return r.height > 2
    return False


# ---------------------------------------------------------------- extraction
pieces = []  # flat stream of line pieces in reading order
page_draw = {}
for pno, page in enumerate(doc):
    draws = page.get_drawings()
    unders = [d['rect'] for d in draws if is_under(d)]
    page_draw[pno] = [d['rect'] for d in draws if is_ink(d)]
    for b in page.get_text('rawdict')['blocks']:
        for l in b.get('lines', []):
            chars = []
            sizes = Counter()
            for s in l['spans']:
                for c in s['chars']:
                    o = ord(c['c'])
                    ch = SYMBOL.get(o, c['c'])
                    chars.append(dict(c=ch, raw=o, bbox=c['bbox'], origin=c['origin'], size=s['size'], font=s['font']))
                    if c['c'].strip():
                        sizes[round(s['size'], 1)] += 1
            if not ''.join(c['c'] for c in chars).strip():
                continue
            dom = sizes.most_common(1)[0][0]
            base = Counter(round(c['origin'][1]) for c in chars if round(c['size'], 1) == dom and c['c'].strip()).most_common(1)[0][0]
            for c in chars:
                c['mode'] = ''
                if c['size'] < dom * 0.85 and c['c'].strip():
                    c['mode'] = 'sub' if c['origin'][1] > base + 0.5 else 'sup'
            text = ''.join(c['c'] for c in chars)
            # candidate option labels: "a)" / "a." at line start or after whitespace
            cuts = []
            for m in re.finditer(r'(?:(?<=^)|(?<=\s))([a-d])\s?(\)|\.(?=\s|$))', text):
                i = m.start(1)
                lc = chars[i]
                x0, y0, x1, y1 = lc['bbox']
                ul = any(abs(r.x0 - x0) < 3 and y0 + (y1 - y0) * 0.5 < r.y0 < y1 + 3 for r in unders)
                end = m.end()
                cuts.append(dict(i=i, end=end, letter=m.group(1), delim=m.group(2), ul=ul,
                                 line_start=not text[:i].strip()))
            bounds = [0] + [c['i'] for c in cuts] + [len(chars)]
            for k in range(len(bounds) - 1):
                seg = chars[bounds[k]:bounds[k + 1]]
                if not ''.join(c['c'] for c in seg).strip():
                    continue
                lab = next((c for c in cuts if c['i'] == bounds[k]), None)
                xs = [c['bbox'][0] for c in seg if c['c'].strip()]
                pieces.append(dict(page=pno, chars=seg, label=lab,
                                   x0=min(xs), y0=min(c['bbox'][1] for c in seg), y1=max(c['bbox'][3] for c in seg),
                                   label_x1=(chars[lab['end'] - 1]['bbox'][2] if lab else None)))


def to_html(chars):
    out, mode, buf = [], '', ''
    def flush():
        nonlocal buf
        if buf:
            t = html.escape(buf)
            out.append(f'<{mode}>{t}</{mode}>' if mode else t)
        buf = ''
    for c in chars:
        m = c['mode'] if c['c'].strip() else mode
        if m != mode:
            flush()
            mode = m
        buf += c['c']
    flush()
    s = ''.join(out)
    s = re.sub(r'\s+', ' ', s)
    # keep word spacing outside sub/sup tags: "R<sub>E </sub>=" -> "R<sub>E</sub> ="
    s = re.sub(r'\s+(</su[bp]>)', r'\1 ', s)
    s = re.sub(r'(<su[bp]>)\s+', r' \1', s)
    s = re.sub(r'\s+', ' ', s)
    return s.strip()


def plain(chars):
    return re.sub(r'\s+', ' ', ''.join(c['c'] for c in chars)).strip()


# ---------------------------------------------------------------- parse
chapters, questions = [], []
cur = None
for pc in pieces:
    t = plain(pc['chars'])
    m = CH_RE.match(t)
    if m and len(t) < 80 and pc['label'] is None:
        chapters.append(dict(id=int(m.group(1)), title=m.group(2).strip()))
        if cur: cur['end'] = (pc['page'], pc['y0'])
        cur = None
        continue
    m = Q_RE.match(t)
    if m and pc['label'] is None:
        if cur: cur['end'] = (pc['page'], pc['y0'])
        # drop the "Câu N (G1|CLO1.1)." prefix from the stem
        n_prefix = m.end()
        acc, k = '', 0
        while k < len(pc['chars']) and len(re.sub(r'\s+', ' ', acc).lstrip()) < len(t[:n_prefix].rstrip()):
            acc += pc['chars'][k]['c']; k += 1
        cur = dict(num=int(m.group(1)), chapter=chapters[-1]['id'], tag=(m.group(2) or '').replace(' ', ''),
                   stem=list(pc['chars'][k:]), options=[], marks=[], heavy=False,
                   start=(pc['page'], pc['y0']), end=None, stem_end=None, stem_bot=(pc['page'], pc['y1']))
        questions.append(cur)
        continue
    if cur is None:
        continue
    if any(c['raw'] in HEAVY_CHARS for c in pc['chars']):
        cur['heavy'] = True
    lab = pc['label']
    n = len(cur['options'])
    accept = False
    if lab:
        if n == 0:
            accept = lab['letter'] == 'a' and lab['line_start']
        elif n < 4:
            accept = lab['letter'] == 'abcd'[n] or lab['delim'] == ')' or lab['line_start']
    if accept:
        if n == 0:
            cur['stem_end'] = (pc['page'], pc['y0'])
        body = pc['chars'][lab['end'] - lab['i']:]
        cur['options'].append(dict(chars=list(body), pieces=[pc]))
        if lab['ul']:
            cur['marks'].append(n)
        continue
    if cur['options']:
        cur['options'][-1]['chars'] += [dict(c=' ', raw=32, bbox=None, origin=None, size=0, font='', mode='')] + pc['chars']
        cur['options'][-1]['pieces'].append(pc)
    else:
        cur['stem'] += [dict(c=' ', raw=32, bbox=None, origin=None, size=0, font='', mode='')] + pc['chars']
        cur['stem_bot'] = (pc['page'], max(pc['y1'], cur['stem_bot'][1] if cur['stem_bot'][0] == pc['page'] else 0))
if cur:
    cur['end'] = (doc.page_count - 1, doc[-1].rect.height)


# ---------------------------------------------------------------- formula detection
def region_has_ink(page, y0, y1):
    return any(y0 - 2 <= r.y0 <= y1 + 2 for r in page_draw[page])


for q in questions:
    p0, ya = q['start']
    p1, yb = q['end']
    for p in range(p0, p1 + 1):
        top = ya if p == p0 else 0
        bot = yb if p == p1 else 1e9
        if region_has_ink(p, top, bot):
            q['heavy'] = True


# ---------------------------------------------------------------- image export
def blank_unders(page):
    for d in page.get_drawings():
        if is_under(d):
            page.draw_rect(d['rect'] + (-0.5, -0.8, 0.5, 0.8), color=None, fill=(1, 1, 1), overlay=True)


def render(page, rect, path):
    """Render a clip, trim white margins, save as black-on-transparent PNG."""
    import numpy as np
    from PIL import Image
    pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=rect, alpha=False)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
    ink = 255 - a.min(axis=2)
    mask = ink > 55
    if not mask.any():
        return None
    ys, xs = np.where(mask)
    pad = 6
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad + 1, a.shape[0])
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad + 1, a.shape[1])
    alpha = ink[y0:y1, x0:x1]
    rgba = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    rgba[:, :, 3] = alpha
    Image.fromarray(rgba, 'RGBA').save(path, optimize=True)
    return dict(w=round((x1 - x0) / 3, 1), h=round((y1 - y0) / 3, 1))


def ink_rows(page, rect):
    import numpy as np
    pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=rect, alpha=False)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
    return ((255 - a.min(axis=2)) > 55).any(axis=1)


def has_ink(page, rect):
    return bool(ink_rows(page, rect).any())


def blank_split(page, rect):
    """y (PDF units) in the middle of the tallest blank horizontal band inside rect."""
    rows = ink_rows(page, rect)
    best, run_start, best_mid = 0, None, len(rows) // 2
    for y, inked in enumerate(list(rows) + [True]):
        if not inked and run_start is None:
            run_start = y
        elif inked and run_start is not None:
            if run_start > 0 and y < len(rows) and y - run_start > best:
                best, best_mid = y - run_start, (run_start + y) // 2
            run_start = None
    return rect.y0 + best_mid / 3


def looks_textual(chars):
    """Plain prose option (e.g. 'Tất cả các câu đều đúng') inside a formula question."""
    if any(c['raw'] in HEAVY_CHARS for c in chars):
        return False
    words = [w for w in plain(chars).split() if len(w) >= 3 and w.isalpha()]
    return len(words) >= 2


clean = pymupdf.open(PDF)
for p in clean:
    blank_unders(p)

LEFT, RIGHT = 70, clean[0].rect.width - 48

for q in questions:
    if not q['heavy'] or len(q['options']) != 4:
        continue
    # option cells: rows of labels on the same baseline
    labs = []
    for i, o in enumerate(q['options']):
        pc = o['pieces'][0]
        labs.append(dict(i=i, page=pc['page'], x=pc['label_x1'] + 1.5, y0=pc['y0'], y1=pc['y1'], lx=pc['x0']))
    rows = []
    for L in labs:
        if rows and rows[-1][0]['page'] == L['page'] and abs(rows[-1][0]['y0'] - L['y0']) < 4:
            rows[-1].append(L)
        else:
            rows.append([L])
    sp, sy = q['stem_end']
    ep, ey = q['end']
    # boundary between consecutive rows = widest blank band between their labels
    bounds = {}
    for ri in range(len(rows) - 1):
        a, b = rows[ri][0], rows[ri + 1][0]
        if a['page'] == b['page']:
            bounds[ri] = blank_split(clean[a['page']], pymupdf.Rect(LEFT, a['y0'], RIGHT, b['y1']))
    for ri, row in enumerate(rows):
        pg = row[0]['page']
        if ri - 1 in bounds:
            top = bounds[ri - 1]
        elif ri == 0 and q['stem_bot'][0] == pg:
            top = q['stem_bot'][1] + 0.5
        else:
            top = 50
        if ri in bounds:
            bot = bounds[ri]
        elif ep == pg:
            bot = ey - 2
        else:
            bot = clean[pg].rect.height - 50
        cells = []
        for k, L in enumerate(row):
            x1 = row[k + 1]['lx'] - 2 if k + 1 < len(row) else RIGHT
            cells.append([L, pymupdf.Rect(L['x'], top, x1, bot)])
        # a label at the end of the line whose formula wrapped onto the next line:
        # split the band at the widest blank gap below the label baseline
        last_L, last_rect = cells[-1]
        if not has_ink(clean[pg], pymupdf.Rect(last_rect.x0, top, last_rect.x1, last_L['y1'] + 4)):
            split = blank_split(clean[pg], pymupdf.Rect(LEFT, last_L['y1'], RIGHT, bot))
            for c in cells[:-1]:
                c[1].y1 = split
            cells[-1][1] = pymupdf.Rect(LEFT, split, RIGHT, bot)
        for L, rect in cells:
            if looks_textual(q['options'][L['i']]['chars']):
                continue
            name = f"q{q['num']}{'abcd'[L['i']]}.png"
            size = render(clean[pg], rect, os.path.join(IMG_DIR, name))
            q['options'][L['i']]['img'] = name
            q['options'][L['i']]['img_size'] = size

# ---------------------------------------------------------------- output
out = dict(chapters=chapters, questions=[])
for q in questions:
    out['questions'].append(dict(
        num=q['num'], chapter=q['chapter'], tag=q['tag'],
        stem=to_html(q['stem']),
        options=[dict(html=to_html(o['chars']), **({'img': o['img'], 'size': o['img_size']} if 'img' in o else {}))
                 for o in q['options']],
        answer=q['marks'][0] if len(q['marks']) == 1 else None,
        heavy=q['heavy'], page=q['start'][0] + 1))
json.dump(out, open(OUT_JSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('chapters', [(c['id'], c['title']) for c in chapters])
print('questions', len(questions), Counter(q['chapter'] for q in questions))
print('option issues', [(q['num'], len(q['options'])) for q in questions if len(q['options']) != 4])
print('mark issues', [(q['num'], q['marks']) for q in questions if len(q['marks']) != 1])
print('heavy', [q['num'] for q in questions if q['heavy']])
print('answer dist', Counter(q['marks'][0] for q in questions if len(q['marks']) == 1))
