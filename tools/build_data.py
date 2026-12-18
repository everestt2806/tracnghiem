"""Turn parsed data.json into the site's assets/data.js and copy formula images."""
import json, os, shutil, sys

S, SITE = sys.argv[1], sys.argv[2]
data = json.load(open(os.path.join(S, 'data.json'), encoding='utf-8'))
qs = {q['num']: q for q in data['questions']}

# --- manual fixes -------------------------------------------------------
# Source marks no answer for 150. Balance-of-payments deficit: foreign currency
# appreciates, domestic currency depreciates, exchange rate rises -> all true.
assert qs[150]['answer'] is None
qs[150]['answer'] = 3

# Inline MathType formula in the stem of 396 has no usable text layer.
garbled = 'L n+L n Y y ×t = ,'
assert garbled in qs[396]['stem'], qs[396]['stem']
qs[396]['stem'] = qs[396]['stem'].replace(
    garbled, 'Y<sub>n+L</sub> = y<sub>n</sub> × t̄<sup>L</sup>,')

assert all(q['answer'] is not None and len(q['options']) == 4 for q in data['questions'])

out = dict(
    chapters=[dict(id=c['id'], title=c['title']) for c in data['chapters']],
    questions=[],
)
img_dir = os.path.join(SITE, 'assets', 'img')
if os.path.isdir(img_dir):
    shutil.rmtree(img_dir)
os.makedirs(img_dir)
for q in data['questions']:
    opts = []
    for o in q['options']:
        if o.get('img'):
            shutil.copy(os.path.join(S, 'img', o['img']), img_dir)
            opts.append(dict(img=o['img'], size=o['size']))
        else:
            opts.append(dict(html=o['html']))
    out['questions'].append(dict(num=q['num'], chapter=q['chapter'], stem=q['stem'], options=opts, answer=q['answer']))

js = ('// Sinh tự động từ "Thị trường tài chính (1).pdf" — đáp án lấy từ chữ cái được gạch chân trong file gốc.\n'
      'window.QUIZ_DATA = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
open(os.path.join(SITE, 'assets', 'data.js'), 'w', encoding='utf-8').write(js)
print('questions', len(out['questions']), 'images', len(os.listdir(img_dir)), 'bytes', len(js.encode()))
