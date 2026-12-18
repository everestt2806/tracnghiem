"""Build assets/data/kinh-te-vi-mo.js from the output of parse_docx.py.

Usage: python tools/build_vimo.py <parsed.json> <site_root>

Adds by hand what the .docx only has as phone photos (questions 109, 110, 168-170, 742),
redraws their PPF graphs as SVG, and patches the few source defects listed below.
"""
import json
import math
import os
import re
import sys

SRC, SITE = sys.argv[1], sys.argv[2]
SUBJECT = 'kinh-te-vi-mo'
IMG_DIR = os.path.join(SITE, 'assets', 'img', SUBJECT)
os.makedirs(IMG_DIR, exist_ok=True)

SECTIONS = [  # (first, last source number, title)
    (1, 178, 'Tổng quan kinh tế vĩ mô'),
    (179, 293, 'Đo lường sản lượng quốc gia'),
    (294, 383, 'Tiêu dùng, tiết kiệm và sản lượng cân bằng'),
    (384, 450, 'Lạm phát và tiền lương'),
    (451, 518, 'Chính sách tài khóa'),
    (519, 626, 'Tiền tệ và chính sách tiền tệ'),
    (627, 728, 'Mô hình IS-LM'),
    (729, 930, 'Bài tập tính toán'),
]

# Source has no highlighted answer for these; solved by hand (see notes in the site data).
SOLVED = {371: 0, 375: 3, 388: 3, 394: 3, 809: 1, 852: 1, 921: 0, 922: 1}


# ---------------------------------------------------------------- figures (SVG)
FONT = 'system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif'


def catmull_rom(pts):
    d = f'M{pts[0][0]:.1f},{pts[0][1]:.1f}'
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f' C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}'
    return d


def ppf_eggs():
    """Trứng (x) – thịt xông khói (y): A(0,40) B(30,35) C(50,20) D(60,0), E(30,20) inside, F(50,35) outside."""
    L, T, S, H = 64, 20, 6, 50 * 6
    X = lambda v: L + v * S
    Y = lambda v: T + H - v * S
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 380" font-family="{FONT}" font-size="14" fill="#000">']
    out.append(f'<path d="M{X(0)},{Y(52)} V{Y(0)} H{X(74)}" fill="none" stroke="#000" stroke-width="1.5"/>')
    for v in range(10, 71, 10):
        out.append(f'<line x1="{X(v)}" y1="{Y(0)}" x2="{X(v)}" y2="{Y(0) + 5}" stroke="#000"/><text x="{X(v)}" y="{Y(0) + 22}" text-anchor="middle">{v}</text>')
    for v in range(10, 51, 10):
        out.append(f'<line x1="{X(0) - 5}" y1="{Y(v)}" x2="{X(0)}" y2="{Y(v)}" stroke="#000"/><text x="{X(0) - 10}" y="{Y(v) + 5}" text-anchor="end">{v}</text>')
    out.append(f'<text x="{X(74)}" y="{Y(0) + 46}" text-anchor="end" font-weight="600">Trứng</text>')
    out.append(f'<text x="{X(0) + 10}" y="{Y(52) + 4}" font-weight="600">Thịt xông khói</text>')
    curve = [(X(0), Y(40)), (X(30), Y(35)), (X(50), Y(20)), (X(60), Y(0))]
    out.append(f'<path d="{catmull_rom(curve)}" fill="none" stroke="#000" stroke-width="2.2"/>')
    pts = dict(A=(0, 40, 10, -10), B=(30, 35, 6, -12), C=(50, 20, 10, -6), D=(60, 0, 8, -10), E=(30, 20, 8, -10), F=(50, 35, 8, -10))
    for k, (x, y, dx, dy) in pts.items():
        out.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="4.5"/><text x="{X(x) + dx}" y="{Y(y) + dy}" font-weight="700">{k}</text>')
    out.append('</svg>')
    return '\n'.join(out)


def ppf_defense():
    """Hàng quốc phòng (x) – hàng tiêu dùng (y): A, B on the curve, C inside, D outside."""
    L, T, W, H = 64, 24, 400, 290
    X = lambda v: L + v / 100 * W
    Y = lambda v: T + H - v / 100 * H
    f = lambda x: 100 * math.sqrt(max(0.0, 1 - (x / 100) ** 2))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 380" font-family="{FONT}" font-size="14" fill="#000">']
    out.append(f'<path d="M{X(0)},{Y(106)} V{Y(0)} H{X(110)}" fill="none" stroke="#000" stroke-width="1.5"/>')
    out.append(f'<text x="{X(0) + 10}" y="{Y(106) + 4}" font-weight="600">Hàng tiêu dùng</text>')
    out.append(f'<text x="{X(110)}" y="{Y(0) + 28}" text-anchor="end" font-weight="600">Hàng quốc phòng</text>')
    pts = [(X(x), Y(f(x))) for x in [i * 2.5 for i in range(41)]]
    out.append('<path d="M' + ' L'.join(f'{a:.1f},{b:.1f}' for a, b in pts) + '" fill="none" stroke="#000" stroke-width="2.2"/>')
    for name, x in (('A', 42), ('B', 80)):
        y = f(x)
        out.append(f'<path d="M{X(0)},{Y(y):.1f} H{X(x)} V{Y(0)}" fill="none" stroke="#000" stroke-width="1" stroke-dasharray="5 4"/>')
        out.append(f'<circle cx="{X(x)}" cy="{Y(y):.1f}" r="4.5"/><text x="{X(x) + 8}" y="{Y(y) - 8:.1f}" font-weight="700">{name}</text>')
    for name, x, y in (('C', 55, 62), ('D', 74, 92)):
        out.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="4.5"/><text x="{X(x) + 8}" y="{Y(y) - 8}" font-weight="700">{name}</text>')
    out.append('</svg>')
    return '\n'.join(out)


open(os.path.join(IMG_DIR, 'ppf-trung.svg'), 'w', encoding='utf-8').write(ppf_eggs())
open(os.path.join(IMG_DIR, 'ppf-quoc-phong.svg'), 'w', encoding='utf-8').write(ppf_defense())


def fig(name, alt):
    return f'<figure class="fig"><img src="assets/img/{SUBJECT}/{name}" alt="{alt}" width="420"></figure>'


EGGS = fig('ppf-trung.svg', 'Đường PPF giữa trứng (trục hoành, 0–70) và thịt xông khói (trục tung, 0–50); A(0;40), B(30;35), C(50;20), D(60;0) nằm trên đường; E(30;20) nằm bên trong; F(50;35) nằm bên ngoài.')
DEFENSE = fig('ppf-quoc-phong.svg', 'Đường PPF giữa hàng quốc phòng (trục hoành) và hàng tiêu dùng (trục tung); A và B nằm trên đường, C nằm bên trong, D nằm bên ngoài.')


def manual(num, stem, options, answer, figure, fixed=False):
    q = dict(num=num, stem=f'{stem}{figure}', options=[dict(html=o) for o in options], answer=answer, note='photo')
    if fixed:
        q['fixed'] = True
    return q


MANUAL = {
    109: manual(109, 'Quan sát đường giới hạn khả năng sản xuất (PPF) dưới đây. Phân tích ý nghĩa của điểm F:', [
        'Một tổ hợp sản xuất có thể đạt được nếu giảm sản xuất trứng đi 20 đơn vị',
        'Một tổ hợp sản xuất có thể đạt được nếu công nghệ đủ tiến bộ',
        'Một tổ hợp sản xuất không hiệu quả do có tài nguyên thất nghiệp',
        'Không có đáp án nào đúng'], 1, EGGS),
    110: manual(110, 'So sánh chi phí cơ hội khi di chuyển từ điểm A đến điểm D trên đường PPF:', [
        'Chi phí cơ hội của trứng tính theo thịt xông khói giảm',
        'Chi phí cơ hội của trứng tính theo thịt xông khói tăng',
        'Chi phí cơ hội của trứng tính theo thịt xông khói không đổi',
        'Nền kinh tế kém hiệu quả hơn'], 1, EGGS),
    168: manual(168, 'Quan sát hình vẽ, hãy phân tích vị trí của điểm A và B để kết luận về khả năng sản xuất:', [
        'Có thể sản xuất với nguồn lực hiện có',
        'Không thể sản xuất với nguồn lực hiện có',
        'Thể hiện việc sử dụng nguồn lực không hiệu quả',
        'Không mong muốn'], 0, DEFENSE),
    169: manual(169, 'Quan sát hình, hãy chỉ ra điểm nào thể hiện nguồn lực chưa được sử dụng hết:', [
        'Điểm A', 'Điểm B', 'Điểm C', 'Điểm D'], 2, DEFENSE, fixed=True),
    170: manual(170, 'Chỉ ra điều mà đường PPF không thể hiện:', [
        'Chi phí cơ hội không đổi',
        'Sự khan hiếm đòi hỏi phải có sự lựa chọn kinh tế',
        'Hình dạng đường PPF chỉ ra quy luật chi phí cơ hội tăng dần',
        'Tăng sản xuất hàng quốc phòng nhiều hơn có nghĩa là phải sản xuất ít hàng tiêu dùng hơn'], 0, DEFENSE),
    742: manual(742, 'Tính toán chi phí cơ hội tại điểm E (sản xuất thêm 20 đơn vị trứng):', [
        'Chi phí cơ hội của 20 đơn vị trứng thêm là 10 đơn vị thịt xông khói',
        'Chi phí cơ hội của 20 đơn vị trứng thêm là 20 đơn vị thịt xông khói',
        'Chi phí cơ hội của 20 đơn vị trứng thêm là 30 đơn vị thịt xông khói',
        'Có thể sản xuất 20 đơn vị trứng thêm mà không ảnh hưởng đến sản xuất thịt xông khói'], 3, EGGS),
}

# ---------------------------------------------------------------- assemble
parsed = json.load(open(SRC, encoding='utf-8'))['questions']
out, seen = [], set()
for q in parsed:
    n = q['num']
    if n == 71 and 7 not in seen:          # "Câu 71Hãy ..." is a typo for Câu 7
        q['num'] = n = 7
    if n == 294:                            # options A and B are missing in the source
        continue
    if n in MANUAL:                         # 109/110: stem in the .docx is just the letter "B"
        q = MANUAL[n]
    for o in q['options']:                  # stray caption that sits between two questions
        o['html'] = re.sub(r'\s*Hình \d+\s*$', '', o['html'])
    if n == 928:                            # "số nhân chi tiêu K = ." — value lost; options imply ΔY = 4·ΔG
        assert 'K = .' in q['stem']
        q['stem'] = q['stem'].replace('K = .', 'K = 4.')
        q['note'] = 'patched'
    if n in SOLVED:
        assert q['answer'] is None, n
        q['answer'] = SOLVED[n]
        q['note'] = 'solved'
    out.append(q)
    seen.add(n)
    if n == 167:
        out += [MANUAL[168], MANUAL[169], MANUAL[170]]
        seen |= {168, 169, 170}
    if n == 740:
        out.append(MANUAL[742])
        seen.add(742)

nums = [q['num'] for q in out]
assert len(nums) == len(set(nums)), 'duplicate numbers'
assert all(q['answer'] is not None and len(q['options']) == 4 for q in out)


def section(n):
    return next(i + 1 for i, (a, b, _) in enumerate(SECTIONS) if a <= n <= b)


def tidy(s):
    """Leftovers of LaTeX in the source text: "$C = 100", "Đầu tư $I = 300", "Y_p", "10.000$ tỷ USD"."""
    s = re.sub(r'\$(?=[A-Za-z])', '', s)
    s = re.sub(r'\$(?= tỷ USD)', '', s)
    s = re.sub(r'(?<=[A-Za-z])_([A-Za-z0-9]{1,2})\b', r'<sub>\1</sub>', s)
    s = re.sub(r'(?<=&#x27;)_([A-Za-z0-9]{1,2})\b', r'<sub>\1</sub>', s)   # I'_m
    return s


questions = []
for q in out:
    stem = tidy(re.sub(r'^[\s:.]+', '', q['stem']))
    item = dict(num=q['num'], chapter=section(q['num']), stem=stem,
                options=[dict(html=tidy(o['html'])) for o in q['options']], answer=q['answer'])
    for k in ('note', 'fixed'):
        if k in q:
            item[k] = q[k]
    questions.append(item)

subject = dict(
    id=SUBJECT, title='Kinh tế vĩ mô', short='Vĩ mô', unit='Phần',
    chapters=[dict(id=i + 1, title=t) for i, (_, _, t) in enumerate(SECTIONS)],
    questions=questions,
)
os.makedirs(os.path.join(SITE, 'assets', 'data'), exist_ok=True)
js = ('// Sinh tự động từ "KINH TẾ VĨ MÔ.docx" bằng tools/parse_docx.py + tools/build_vimo.py.\n'
      '// Đáp án lấy từ phương án được tô highlight trong file gốc.\n'
      '(window.QUIZ_SUBJECTS = window.QUIZ_SUBJECTS || []).push('
      + json.dumps(subject, ensure_ascii=False, separators=(',', ':')) + ');\n')
path = os.path.join(SITE, 'assets', 'data', f'{SUBJECT}.js')
open(path, 'w', encoding='utf-8').write(js)

from collections import Counter
print('questions', len(questions), 'bytes', len(js.encode()))
print('per section', sorted(Counter(q['chapter'] for q in questions).items()))
print('notes', Counter(q.get('note') for q in questions))
