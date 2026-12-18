"""Build assets/data/tttc.js (Thị trường tài chính) from the output of parse_pdf.py.

Usage: python tools/build_data.py <dir with data.json + img/> <site_root>
"""
import json, os, shutil, sys

S, SITE = sys.argv[1], sys.argv[2]
SUBJECT = 'tttc'
data = json.load(open(os.path.join(S, 'data.json'), encoding='utf-8'))
qs = {q['num']: q for q in data['questions']}

# --- manual fixes -------------------------------------------------------
# Source marks no answer for 150. Balance-of-payments deficit: foreign currency
# appreciates, domestic currency depreciates, exchange rate rises -> all true.
assert qs[150]['answer'] is None
qs[150]['answer'] = 3
qs[150]['note'] = 'solved'

# Inline MathType formula in the stem of 396 has no usable text layer.
garbled = 'L n+L n Y y ×t = ,'
assert garbled in qs[396]['stem'], qs[396]['stem']
qs[396]['stem'] = qs[396]['stem'].replace(
    garbled, 'Y<sub>n+L</sub> = y<sub>n</sub> × t̄<sup>L</sup>,')
qs[396]['note'] = 'patched'

assert all(q['answer'] is not None and len(q['options']) == 4 for q in data['questions'])

img_dir = os.path.join(SITE, 'assets', 'img', SUBJECT)
if os.path.isdir(img_dir):
    shutil.rmtree(img_dir)
os.makedirs(img_dir)
questions = []
for q in data['questions']:
    opts = []
    for o in q['options']:
        if o.get('img'):
            shutil.copy(os.path.join(S, 'img', o['img']), img_dir)
            opts.append(dict(img=o['img'], size=o['size']))
        else:
            opts.append(dict(html=o['html']))
    item = dict(num=q['num'], chapter=q['chapter'], stem=q['stem'], options=opts, answer=q['answer'])
    if q.get('note'):
        item['note'] = q['note']
    questions.append(item)

subject = dict(
    id=SUBJECT, title='Thị trường tài chính', short='TTTC', unit='Chương',
    imgBase=f'assets/img/{SUBJECT}/',
    chapters=[dict(id=c['id'], title=c['title'].strip().lower().capitalize()) for c in data['chapters']],
    questions=questions,
)
os.makedirs(os.path.join(SITE, 'assets', 'data'), exist_ok=True)
js = ('// Sinh tự động từ "Thị trường tài chính (1).pdf" bằng tools/parse_pdf.py + tools/build_data.py.\n'
      '// Đáp án lấy từ chữ cái được gạch chân trong file gốc.\n'
      '(window.QUIZ_SUBJECTS = window.QUIZ_SUBJECTS || []).push('
      + json.dumps(subject, ensure_ascii=False, separators=(',', ':')) + ');\n')
open(os.path.join(SITE, 'assets', 'data', f'{SUBJECT}.js'), 'w', encoding='utf-8').write(js)
print('questions', len(questions), 'images', len(os.listdir(img_dir)), 'bytes', len(js.encode()))
