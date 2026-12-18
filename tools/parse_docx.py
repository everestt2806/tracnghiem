"""Parse a Word (.docx) question bank into structured questions.

Usage: python -P tools/parse_docx.py <file.docx> <out.json>

Conventions of the source file:
  * each question starts with a line "Câu N: ..." (optionally "CLO x" after the number)
  * options are labelled "A." .. "D.", one per line or several on one line
  * the correct option is highlighted (w:highlight) in Word
  * formulas are Word equations (OMML) -> converted to MathML
  * tables inside a question stem are kept as HTML tables
Photos of questions (screenshots) are skipped here and supplied by hand in build_data.py.
"""
import html
import json
import re
import sys
import zipfile
from collections import Counter

from lxml import etree

SRC, OUT = sys.argv[1], sys.argv[2]

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
w = lambda t: f'{{{W}}}{t}'
m = lambda t: f'{{{M}}}{t}'

OBJ = '￼'  # placeholder char for a math/table atom inside a line


# ---------------------------------------------------------------- OMML -> MathML
def mml_tokens(text, normal):
    if normal:
        return f'<mtext>{html.escape(text)}</mtext>'
    out = []
    for tok in re.findall(r'\d+(?:[.,]\d+)*|[A-Za-zÀ-ỹ]+|\s+|.', text):
        if tok.isspace():
            continue
        if tok[0].isdigit():
            out.append(f'<mn>{html.escape(tok)}</mn>')
        elif tok[0].isalpha():
            out.append(f'<mi>{html.escape(tok)}</mi>')
        else:
            out.append(f'<mo>{html.escape(tok)}</mo>')
    return ''.join(out)


def mml(el):
    tag = etree.QName(el).localname
    kids = lambda name: el.findall(m(name))
    row = lambda e: f'<mrow>{"".join(mml(c) for c in e)}</mrow>' if e is not None else '<mrow></mrow>'
    if tag == 'r':
        text = ''.join(t.text or '' for t in el.iter(m('t')))
        rpr = el.find(m('rPr'))
        normal = rpr is not None and rpr.find(m('nor')) is not None
        return mml_tokens(text, normal)
    if tag == 'sSub':
        return f'<msub>{row(el.find(m("e")))}{row(el.find(m("sub")))}</msub>'
    if tag == 'sSup':
        return f'<msup>{row(el.find(m("e")))}{row(el.find(m("sup")))}</msup>'
    if tag == 'sSubSup':
        return f'<msubsup>{row(el.find(m("e")))}{row(el.find(m("sub")))}{row(el.find(m("sup")))}</msubsup>'
    if tag == 'f':
        return f'<mfrac>{row(el.find(m("num")))}{row(el.find(m("den")))}</mfrac>'
    if tag == 'd':
        pr = el.find(m('dPr'))
        val = lambda n, d: (pr.find(m(n)).get(m('val')) if pr is not None and pr.find(m(n)) is not None else d)
        beg, end, sep = val('begChr', '('), val('endChr', ')'), val('sepChr', '|')
        inner = f'<mo>{html.escape(sep)}</mo>'.join(row(e) for e in kids('e'))
        return f'<mrow><mo>{html.escape(beg)}</mo>{inner}<mo>{html.escape(end)}</mo></mrow>'
    if tag == 'rad':
        deg = el.find(m('deg'))
        if deg is not None and len(deg):
            return f'<mroot>{row(el.find(m("e")))}{row(deg)}</mroot>'
        return f'<msqrt>{row(el.find(m("e")))}</msqrt>'
    if tag in ('ctrlPr', 'rPr', 'sSubPr', 'sSupPr', 'fPr', 'dPr', 'radPr'):
        return ''
    # containers (e, num, den, oMath, box, ...) -> children
    return ''.join(mml(c) for c in el)


def math_html(om):
    return f'<math>{mml(om)}</math>'


# ---------------------------------------------------------------- table -> HTML
def table_html(tbl):
    rows = []
    for tr in tbl.iter(w('tr')):
        cells = []
        for tc in tr.findall(w('tc')):
            txt = ' '.join(''.join(t.text or '' for t in p.iter(w('t'))).strip() for p in tc.findall(w('p'))).strip()
            cells.append(html.escape(txt))
        rows.append(cells)
    if not rows:
        return ''
    head = ''.join(f'<th scope="col">{c}</th>' for c in rows[0])
    body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows[1:])
    return f'<div class="table-wrap"><table class="data"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


# ---------------------------------------------------------------- body -> lines
# a line is a list of cells: dict(c=char, hl=bool) or dict(c=OBJ, html=str, kind='math'|'table')
def run_highlighted(r):
    rpr = r.find(w('rPr'))
    if rpr is None:
        return False
    h = rpr.find(w('highlight'))
    return h is not None and h.get(w('val')) not in (None, 'none')


def walk_para(p, lines):
    def emit_text(text, hl):
        for ch in text:
            lines[-1].append(dict(c=ch, hl=hl))

    def visit(el):
        tag = etree.QName(el)
        if tag.namespace == M and tag.localname in ('oMath', 'oMathPara'):
            for om in ([el] if tag.localname == 'oMath' else el.iter(m('oMath'))):
                hl = any(run_highlighted(r) for r in om.iter(m('r')))
                lines[-1].append(dict(c=OBJ, html=math_html(om), kind='math', hl=hl))
            return
        if tag.namespace != W:
            return
        name = tag.localname
        if name in ('pPr', 'del', 'instrText', 'drawing', 'pict', 'fldChar'):
            return
        if name == 'r':
            hl = run_highlighted(el)
            for c in el:
                cn = etree.QName(c).localname
                if cn == 't':
                    emit_text(c.text or '', hl)
                elif cn == 'tab':
                    emit_text(' ', hl)
                elif cn in ('br', 'cr'):
                    lines.append([])
                elif cn == 'noBreakHyphen':
                    emit_text('-', hl)
            return
        for c in el:
            visit(c)

    lines.append([])
    for c in p:
        visit(c)


with zipfile.ZipFile(SRC) as z:
    root = etree.fromstring(z.read('word/document.xml'))
body = root.find(w('body'))
lines = []
for el in body:
    name = etree.QName(el).localname
    if name == 'p':
        walk_para(el, lines)
    elif name == 'tbl':
        lines.append([dict(c=OBJ, html=table_html(el), kind='table', hl=False)])


def text_of(cells):
    return ''.join(c['c'] for c in cells)


# ---------------------------------------------------------------- questions
Q_RE = re.compile(r'^\s*C[âa]u\s*(\d+)\s*[:.]*\s*(?:\(?\s*CLO\s*\d*\s*\)?\s*[:.]*\s*)?', re.I)
ANS_NOTE_RE = re.compile(r'^\s*(\d{2,3}\s*[A-D]\s*,?\s*)+$')   # "170 A, 169 C, 168A", "742 D"

questions = []
cur = None
for ln in lines:
    t = text_of(ln)
    if ANS_NOTE_RE.match(t):
        continue
    mq = Q_RE.match(t)
    if mq:
        cur = dict(num=int(mq.group(1)), cells=ln[mq.end():])
        questions.append(cur)
        continue
    if cur is not None:
        cur['cells'] = cur['cells'] + [dict(c='\n', hl=False)] + ln

# "A." / "B)" after whitespace or a digit ("Tăng 50D. Tăng 36"), or a bare letter
# at line start directly followed by an equation ("B <math>")
LABEL_RE = re.compile(r'(?:(?<=^)|(?<=[\s\d]))([A-D])\s*[.)]|(?:(?<=^)|(?<=\n))[ \t]*([A-D])[ \t]*(?=' + OBJ + ')')


def split_options(cells):
    """Return (stem_cells, {letter: (label_start, body_start, body_end)}) or None."""
    text = text_of(cells)
    cands = [(mo.group(1) or mo.group(2), mo.start(), mo.end()) for mo in LABEL_RE.finditer(text)]
    chosen = None
    # 1) ordered chain A < B < C < D; keep the last one so a stray "điểm A." in the stem is skipped
    for i, (L, s, e) in enumerate(cands):
        if L != 'A':
            continue
        chain, pos = [cands[i]], i
        for want in 'BCD':
            nxt = next((k for k in range(pos + 1, len(cands)) if cands[k][0] == want), None)
            if nxt is None:
                break
            chain.append(cands[nxt])
            pos = nxt
        if len(chain) == 4:
            chosen = chain
    # 2) two-column layouts read row by row ("A ... C" / "B ... D"): any order, each letter once
    if not chosen:
        for i, (L, s, e) in enumerate(cands):
            if L == 'A':
                rest = cands[i:]
                if sorted(c[0] for c in rest) == list('ABCD'):
                    chosen = rest
                    break
    if not chosen:
        return None
    chosen = sorted(chosen, key=lambda c: c[1])
    stem = cells[:chosen[0][1]]
    opts = {}
    for k, (L, s, e) in enumerate(chosen):
        end = chosen[k + 1][1] if k + 1 < len(chosen) else len(cells)
        opts[L] = dict(label=cells[s:e], body=cells[e:end])
    return stem, [opts[L] for L in 'ABCD']


def to_html(cells, keep_breaks):
    out, buf = [], ''
    for c in cells:
        if c['c'] == OBJ:
            out.append(html.escape(buf)); buf = ''
            out.append(c['html'])
        else:
            buf += c['c']
    out.append(html.escape(buf))
    s = ''.join(out)
    s = re.sub(r'\$([^$\n]{1,40})\$', r'<i>\1</i>', s)       # stray LaTeX-style $k$
    s = re.sub(r'[ \t ]+', ' ', s)
    s = re.sub(r' *\n *', '\n', s).strip()
    if keep_breaks:
        s = re.sub(r'\n+', '<br>', s)
    else:
        s = s.replace('\n', ' ')
    return s.strip()


def hl_score(o):
    return sum(1 for c in o['label'] + o['body'] if c.get('hl') and (c['c'] == OBJ or c['c'].strip()))


parsed, problems = [], []
for q in questions:
    sp = split_options(q['cells'])
    stem_text = text_of(q['cells']).strip()
    if sp is None:
        problems.append((q['num'], 'no-options', stem_text[:80]))
        parsed.append(dict(num=q['num'], stem=to_html(q['cells'], True), options=[], answer=None))
        continue
    stem, opts = sp
    scores = [hl_score(o) for o in opts]
    top = max(scores)
    answer = scores.index(top) if top > 0 and scores.count(top) == 1 else None
    if answer is None:
        problems.append((q['num'], 'answer', scores))
    elif sorted(scores)[-2] > 0:
        problems.append((q['num'], 'multi-hl', scores))
    parsed.append(dict(
        num=q['num'],
        stem=to_html(stem, True),
        options=[dict(html=to_html(o['body'], False)) for o in opts],
        answer=answer,
    ))

json.dump(dict(questions=parsed), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('questions', len(parsed))
print('answer dist', Counter(q['answer'] for q in parsed))
print('dup nums', [n for n, k in Counter(q['num'] for q in parsed).items() if k > 1])
print('problems', len(problems))
for p in problems:
    print('  ', p)
