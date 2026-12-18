(() => {
  'use strict';

  const DATA = window.QUIZ_DATA;
  const SET_SIZE = 25;          // target questions per lesson
  const RANDOM_SIZE = 30;
  const LETTERS = ['A', 'B', 'C', 'D'];
  const IMG_SCALE = 1.55;       // PDF points -> CSS px for formula images

  const $main = document.getElementById('main');

  // ------------------------------------------------------------ storage
  const store = {
    get(key, fallback) {
      try {
        const raw = localStorage.getItem('tn:v1:' + key);
        return raw == null ? fallback : JSON.parse(raw);
      } catch { return fallback; }
    },
    set(key, value) {
      try { localStorage.setItem('tn:v1:' + key, JSON.stringify(value)); } catch { /* private mode */ }
    },
  };

  const stats = store.get('stats', { q: {}, sets: {} });      // q: num -> 1 (đúng) | 0 (sai)
  const attempts = store.get('attempts', {});                 // setId -> attempt
  const prefs = store.get('prefs', { shuffleQ: false });
  const saveStats = () => store.set('stats', stats);
  const saveAttempts = () => store.set('attempts', attempts);
  const savePrefs = () => store.set('prefs', prefs);

  // ------------------------------------------------------------ data model
  const byNum = new Map(DATA.questions.map(q => [q.num, q]));
  const sentence = s => { const t = s.trim().toLocaleLowerCase('vi'); return t.charAt(0).toLocaleUpperCase('vi') + t.slice(1); };
  const plain = html => (html || '').replace(/<[^>]+>/g, '');

  const chapters = DATA.chapters.map(c => ({
    id: c.id,
    title: sentence(c.title),
    qs: DATA.questions.filter(q => q.chapter === c.id).map(q => q.num),
  }));

  const sets = [];
  for (const ch of chapters) {
    const n = ch.qs.length;
    const parts = Math.max(1, Math.ceil(n / SET_SIZE));
    const base = Math.floor(n / parts);
    const extra = n % parts;
    ch.sets = [];
    let at = 0;
    for (let p = 0; p < parts; p++) {
      const len = base + (p < extra ? 1 : 0);
      const qs = ch.qs.slice(at, at + len);
      at += len;
      const set = {
        id: `c${ch.id}-b${p + 1}`, chapter: ch, index: p + 1, qs,
        kicker: `Chương ${ch.id}`, title: `Bài ${p + 1}`,
      };
      ch.sets.push(set);
      sets.push(set);
    }
  }
  const setById = new Map(sets.map(s => [s.id, s]));

  const wrongPool = () => DATA.questions.filter(q => stats.q[q.num] === 0).map(q => q.num);
  const DYNAMIC = {
    'on-tap': { id: 'on-tap', kicker: 'Ôn tập', title: 'Ôn câu sai', pool: wrongPool, dynamic: true },
    'ngau-nhien': {
      id: 'ngau-nhien', kicker: 'Tổng hợp', title: `Đề ngẫu nhiên ${RANDOM_SIZE} câu`, dynamic: true,
      pool: () => shuffle(DATA.questions.map(q => q.num)).slice(0, RANDOM_SIZE),
    },
  };
  const findSet = id => setById.get(id) || DYNAMIC[id] || null;

  // ------------------------------------------------------------ shuffling
  function shuffle(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  // "Tất cả đều đúng", "Cả a và b"... only make sense in their original slot.
  const PIN_RE = /tất cả|cả hai|đều (đúng|sai)|các (câu|ý|phương án|đáp án) trên|không có (câu|ý|phương án|đáp án)|^cả\s/i;
  const LETTER_REF_RE = /(^|[\s(])[a-d]\s*(,|và|hoặc|&)\s*[a-d]\b/i;

  function optionOrder(q) {
    const idx = q.options.map((_, i) => i);
    const texts = q.options.map(o => plain(o.html));
    if (texts.some(t => LETTER_REF_RE.test(t))) return idx;
    const pinned = texts.map(t => PIN_RE.test(t));
    const free = shuffle(idx.filter(i => !pinned[i]));
    let k = 0;
    return idx.map(i => (pinned[i] ? i : free[k++]));
  }

  function newAttempt(set) {
    let qs = set.dynamic ? set.pool() : set.qs.slice();
    if (prefs.shuffleQ && !set.dynamic) shuffle(qs);
    const att = {
      id: set.id, qs, idx: 0, ans: {}, done: false, started: Date.now(),
      order: Object.fromEntries(qs.map(n => [n, optionOrder(byNum.get(n))])),
    };
    attempts[set.id] = att;
    saveAttempts();
    return att;
  }

  const tally = att => {
    let ok = 0, bad = 0;
    for (const n of att.qs) {
      if (!(n in att.ans)) continue;
      if (att.ans[n] === byNum.get(n).answer) ok++; else bad++;
    }
    return { ok, bad, skip: att.qs.length - ok - bad, total: att.qs.length };
  };

  // ------------------------------------------------------------ helpers
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);

  const ICON = {
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    x: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    back: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>',
    next: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>',
    chev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>',
    redo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>',
    shuffle: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m18 14 4 4-4 4M18 2l4 4-4 4"/><path d="M2 18h1.973a4 4 0 0 0 3.3-1.7l5.454-8.6a4 4 0 0 1 3.3-1.7H22M2 6h1.972a4 4 0 0 1 3.6 2.2M22 18h-6.041a4 4 0 0 1-3.3-1.8l-.359-.45"/></svg>',
    target: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/></svg>',
    list: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>',
  };

  function optionBody(opt, letter) {
    if (opt.img) {
      const w = Math.round(opt.size.w * IMG_SCALE);
      return `<span class="formula-box"><img class="formula" src="assets/img/${opt.img}" width="${w}" alt="Công thức phương án ${letter}" loading="lazy"></span>`;
    }
    return opt.html;
  }

  function meter(t, cls = 'meter') {
    const w = v => `${(v / t.total) * 100}%`;
    return `<div class="${cls}" aria-hidden="true">${t.ok ? `<span class="m-ok" style="width:${w(t.ok)}"></span>` : ''}${t.bad ? `<span class="m-bad" style="width:${w(t.bad)}"></span>` : ''}${t.skip && cls === 'split' ? `<span class="m-skip" style="width:${w(t.skip)}"></span>` : ''}</div>`;
  }

  // ------------------------------------------------------------ view: home
  function renderHome() {
    document.title = 'Trắc nghiệm Thị trường tài chính';
    const total = DATA.questions.length;
    const done = Object.keys(stats.q).length;
    const right = Object.values(stats.q).filter(v => v === 1).length;
    const wrong = done - right;

    const setTile = s => {
      const att = attempts[s.id];
      const best = stats.sets[s.id];
      const first = byNum.get(s.qs[0]).num, last = byNum.get(s.qs[s.qs.length - 1]).num;
      let status = `<div class="set-status">${s.qs.length} câu · chưa làm</div>`;
      if (att && !att.done && Object.keys(att.ans).length) {
        const t = tally(att);
        status = `<div class="set-status"><span class="live">Đang làm · ${t.ok + t.bad}/${t.total}</span></div>${meter(t)}`;
      } else if (best) {
        status = `<div class="set-status">Lần gần nhất <b>${best.last}/${best.total}</b>${best.best > best.last ? ` · cao nhất ${best.best}` : ''}</div>
          ${meter({ ok: best.last, bad: best.total - best.last, skip: 0, total: best.total })}`;
      }
      return `<li><a class="set" href="#/bai/${s.id}">
          <div class="set-top"><span class="set-name">${s.title}</span><span class="set-range">Câu ${first}–${last}</span></div>
          ${status}
        </a></li>`;
    };

    $main.innerHTML = `
      <div class="page enter">
        <section class="intro">
          <p class="eyebrow">Ngân hàng câu hỏi</p>
          <h1>Thị trường tài chính</h1>
          <p class="lede">${total} câu trắc nghiệm, chia thành ${sets.length} bài theo ${chapters.length} chương. Chọn đáp án là biết đúng sai ngay, vị trí đáp án được đảo lại mỗi lần làm.</p>
          <dl class="overview">
            <div><dt>Đã làm</dt><dd>${done}<small> / ${total}</small></dd></div>
            <div><dt>Tỉ lệ đúng</dt><dd>${done ? pct(right, done) + '%' : '—'}</dd></div>
            <div><dt>Câu sai cần ôn</dt><dd>${wrong}</dd></div>
          </dl>
          <div class="quick">
            <a class="quick-card is-wrong" href="#/bai/on-tap" ${wrong ? '' : 'aria-disabled="true" tabindex="-1"'}>
              <span class="qc-icon">${ICON.target}</span>
              <span><strong>Ôn câu sai</strong><span class="sub">${wrong ? `${wrong} câu bạn đang làm sai` : 'Chưa có câu sai nào'}</span></span>
              <span class="chev">${ICON.chev}</span>
            </a>
            <a class="quick-card" href="#/bai/ngau-nhien">
              <span class="qc-icon">${ICON.shuffle}</span>
              <span><strong>Đề ngẫu nhiên</strong><span class="sub">${RANDOM_SIZE} câu trộn từ cả ${chapters.length} chương</span></span>
              <span class="chev">${ICON.chev}</span>
            </a>
          </div>
          <div class="prefs">
            <label class="switch">
              <input type="checkbox" id="pref-shuffle" ${prefs.shuffleQ ? 'checked' : ''}>
              <span class="track"></span>
              <span>Đảo cả thứ tự câu hỏi trong bài</span>
            </label>
          </div>
        </section>

        ${chapters.map(ch => `
          <section class="chapter" aria-labelledby="ch-${ch.id}">
            <div class="chapter-head">
              <span class="ch-no">Chương ${String(ch.id).padStart(2, '0')}</span>
              <h2 id="ch-${ch.id}">${esc(ch.title)}</h2>
              <span class="ch-meta">${ch.qs.length} câu · ${ch.sets.length} bài</span>
            </div>
            <ol class="sets">${ch.sets.map(setTile).join('')}</ol>
          </section>`).join('')}
      </div>`;

    document.getElementById('pref-shuffle').addEventListener('change', e => {
      prefs.shuffleQ = e.target.checked;
      savePrefs();
    });
  }

  // ------------------------------------------------------------ view: quiz
  let quiz = null; // { set, att }

  function startQuiz(id) {
    const set = findSet(id);
    if (!set) return go('#/');
    let att = attempts[id];
    if (!att || att.done) {
      if (set.dynamic && set.pool().length === 0) return renderEmpty(set);
      att = newAttempt(set);
    }
    quiz = { set, att };
    document.title = `${set.kicker} · ${set.title} — Trắc nghiệm TTTC`;

    $main.innerHTML = `
      <div class="quiz-bar">
        <div class="quiz-bar-inner">
          <a class="icon-btn" href="#/" aria-label="Về danh sách bài">${ICON.back}</a>
          <div class="quiz-title"><div class="t1">${esc(set.kicker)}</div><div class="t2">${esc(set.title)}</div></div>
          <div class="tally" aria-label="Kết quả tạm thời">
            <span class="t-ok">${ICON.check}<span id="tally-ok">0</span><span class="sr">đúng</span></span>
            <span class="t-bad">${ICON.x}<span id="tally-bad">0</span><span class="sr">sai</span></span>
          </div>
        </div>
        <div class="progress"><span id="progress"></span></div>
      </div>
      <div class="page page-narrow">
        <article class="qcard" id="qcard"></article>
        <div class="qnav">
          <button class="btn" id="btn-prev" type="button">${ICON.back}Câu trước</button>
          <button class="btn btn-primary" id="btn-next" type="button"></button>
        </div>
        <section class="board" aria-labelledby="board-title">
          <div class="board-head">
            <h2 id="board-title">Bảng câu hỏi</h2>
            <div class="board-legend"><span><i style="background:var(--ok)"></i>Đúng</span><span><i style="background:var(--bad)"></i>Sai</span><span><i style="background:var(--line-2)"></i>Chưa làm</span></div>
          </div>
          <div class="qgrid" id="qgrid"></div>
          <div class="board-foot">
            <p class="hint">Phím tắt: <kbd>1</kbd>–<kbd>4</kbd> chọn đáp án · <kbd>←</kbd> <kbd>→</kbd> chuyển câu</p>
            <button class="btn btn-ghost" id="btn-finish" type="button">Nộp bài</button>
          </div>
        </section>
      </div>
      <dialog id="confirm">
        <h2>Nộp bài?</h2>
        <p id="confirm-text"></p>
        <div class="actions">
          <button class="btn" value="cancel" id="confirm-no" type="button">Làm tiếp</button>
          <button class="btn btn-primary" id="confirm-yes" type="button">Nộp bài</button>
        </div>
      </dialog>`;

    document.getElementById('btn-prev').addEventListener('click', () => goTo(quiz.att.idx - 1));
    document.getElementById('btn-next').addEventListener('click', onNext);
    document.getElementById('btn-finish').addEventListener('click', () => finish(false));
    document.getElementById('qgrid').addEventListener('click', e => {
      const b = e.target.closest('button[data-i]');
      if (b) goTo(+b.dataset.i);
    });
    const dlg = document.getElementById('confirm');
    document.getElementById('confirm-no').addEventListener('click', () => dlg.close());
    document.getElementById('confirm-yes').addEventListener('click', () => { dlg.close(); finish(true); });

    renderQuestion(false);
  }

  function renderQuestion(animate = true) {
    const { att } = quiz;
    const n = att.qs[att.idx];
    const q = byNum.get(n);
    const order = att.order[n];
    const card = document.getElementById('qcard');
    card.innerHTML = `
      <div class="qmeta">
        <span class="qpos">Câu <b>${att.idx + 1}</b> / ${att.qs.length}</span>
        <span>${quiz.set.dynamic ? `Chương ${q.chapter} · ` : ''}Câu gốc ${q.num}</span>
      </div>
      <h2 class="stem" id="stem" tabindex="-1">${q.stem}</h2>
      <div class="options" role="group" aria-labelledby="stem">
        ${order.map((orig, i) => `
          <button class="opt" type="button" data-i="${i}">
            <span class="key">${LETTERS[i]}</span>
            <span class="opt-text">${optionBody(q.options[orig], LETTERS[i])}</span>
            <span class="mark"></span>
          </button>`).join('')}
      </div>
      <p class="feedback" id="feedback" aria-live="polite"></p>`;
    card.querySelector('.options').addEventListener('click', e => {
      const b = e.target.closest('.opt');
      if (b && !b.disabled) pick(+b.dataset.i);
    });
    if (animate) { card.classList.remove('enter'); void card.offsetWidth; card.classList.add('enter'); }
    paint();
  }

  function paint() {
    const { att } = quiz;
    const n = att.qs[att.idx];
    const q = byNum.get(n);
    const order = att.order[n];
    const answered = n in att.ans;
    const chosen = att.ans[n];

    document.querySelectorAll('#qcard .opt').forEach((b, i) => {
      const orig = order[i];
      const isAnswer = orig === q.answer;
      const isPicked = answered && orig === chosen;
      b.disabled = answered;
      b.classList.toggle('is-correct', answered && isAnswer);
      b.classList.toggle('is-wrong', isPicked && !isAnswer);
      b.classList.toggle('is-picked', isPicked);
      b.classList.toggle('is-dim', answered && !isAnswer && !isPicked);
      b.querySelector('.mark').innerHTML = answered && isAnswer ? ICON.check : isPicked ? ICON.x : '';
      b.setAttribute('aria-label', `${LETTERS[i]}. ${b.querySelector('.opt-text').textContent.trim() || 'Công thức'}${answered ? (isAnswer ? ' — đáp án đúng' : isPicked ? ' — bạn chọn, sai' : '') : ''}`);
    });

    const fb = document.getElementById('feedback');
    if (!answered) {
      fb.className = 'feedback';
      fb.innerHTML = '';
    } else if (chosen === q.answer) {
      fb.className = 'feedback ok';
      fb.innerHTML = `${ICON.check}Chính xác.`;
    } else {
      fb.className = 'feedback bad';
      fb.innerHTML = `${ICON.x}Chưa đúng. Đáp án đúng là ${LETTERS[order.indexOf(q.answer)]}.`;
    }

    const t = tally(att);
    document.getElementById('tally-ok').textContent = t.ok;
    document.getElementById('tally-bad').textContent = t.bad;
    document.getElementById('progress').style.width = `${pct(t.ok + t.bad, t.total)}%`;

    const last = att.idx === att.qs.length - 1;
    document.getElementById('btn-prev').disabled = att.idx === 0;
    document.getElementById('btn-next').innerHTML = last ? 'Xem kết quả' : `Câu tiếp${ICON.next}`;

    document.getElementById('qgrid').innerHTML = att.qs.map((num, i) => {
      const has = num in att.ans;
      const ok = has && att.ans[num] === byNum.get(num).answer;
      const cls = has ? (ok ? 'g-ok' : 'g-bad') : '';
      const state = has ? (ok ? 'đúng' : 'sai') : 'chưa làm';
      return `<button type="button" data-i="${i}" class="${cls}" aria-label="Câu ${i + 1}, ${state}" ${i === att.idx ? 'aria-current="true"' : ''}>${i + 1}</button>`;
    }).join('');
  }

  function pick(i) {
    const { att } = quiz;
    const n = att.qs[att.idx];
    if (n in att.ans) return;
    const q = byNum.get(n);
    const orig = att.order[n][i];
    att.ans[n] = orig;
    stats.q[n] = orig === q.answer ? 1 : 0;
    saveAttempts();
    saveStats();
    paint();
    document.querySelector(`#qcard .opt[data-i="${i}"]`)?.focus({ preventScroll: true });
  }

  function goTo(i) {
    const { att } = quiz;
    if (i < 0 || i >= att.qs.length || i === att.idx) return;
    att.idx = i;
    saveAttempts();
    renderQuestion();
    const bar = document.querySelector('.quiz-bar');
    const top = document.getElementById('qcard').getBoundingClientRect().top;
    if (top < bar.offsetHeight || top > window.innerHeight * 0.5) {
      window.scrollTo({ top: window.scrollY + top - bar.offsetHeight - 12, behavior: 'smooth' });
    }
  }

  function onNext() {
    const { att } = quiz;
    if (att.idx < att.qs.length - 1) goTo(att.idx + 1);
    else finish(false);
  }

  function finish(confirmed) {
    const { att, set } = quiz;
    const t = tally(att);
    if (!confirmed && t.skip > 0) {
      document.getElementById('confirm-text').textContent =
        `Bạn còn ${t.skip} câu chưa làm. Các câu này sẽ được tính là chưa trả lời.`;
      document.getElementById('confirm').showModal();
      return;
    }
    att.done = true;
    att.finished = Date.now();
    if (!set.dynamic) {
      const prev = stats.sets[set.id];
      stats.sets[set.id] = { last: t.ok, best: Math.max(t.ok, prev ? prev.best : 0), total: t.total, at: att.finished };
      saveStats();
    }
    saveAttempts();
    go(`#/ket-qua/${set.id}`);
  }

  // ------------------------------------------------------------ view: result
  function renderResult(id) {
    const set = findSet(id);
    const att = attempts[id];
    if (!set || !att || !att.done) return go('#/');
    quiz = null;
    document.title = `Kết quả ${set.title} — Trắc nghiệm TTTC`;
    const t = tally(att);
    const p = pct(t.ok, t.total);
    const verdict =
      p >= 90 ? 'Rất tốt, gần như tuyệt đối.' :
      p >= 70 ? 'Khá chắc. Xem lại vài câu sai bên dưới là ổn.' :
      p >= 50 ? 'Ở mức trung bình, nên ôn lại phần này rồi làm lại.' :
      'Cần ôn thêm. Đọc kỹ các câu sai bên dưới rồi làm lại bài.';

    const idx = sets.indexOf(set);
    const next = idx >= 0 ? sets[idx + 1] : null;
    const missed = att.qs.filter(n => att.ans[n] !== byNum.get(n).answer);

    const answerLine = (cls, label, q, orig) => {
      if (orig == null) return `<div class="ri-line none"><span class="lbl">${label}</span><span class="val">Chưa trả lời</span></div>`;
      const pos = att.order[q.num].indexOf(orig);
      return `<div class="ri-line ${cls}"><span class="lbl">${label}</span><span class="val"><b>${LETTERS[pos]}.</b> ${optionBody(q.options[orig], LETTERS[pos])}</span></div>`;
    };

    $main.innerHTML = `
      <div class="page page-narrow enter">
        <section class="result-head" aria-labelledby="res-title">
          <p class="eyebrow" id="res-title">${esc(set.kicker)} · ${esc(set.title)} — Kết quả</p>
          <div class="score" aria-label="${t.ok} trên ${t.total} câu đúng"><span class="big">${t.ok}</span><span class="of">/${t.total}</span></div>
          <p class="verdict">Đúng ${p}% số câu. ${verdict}</p>
          ${meter(t, 'split')}
          <ul class="legend">
            <li><i style="background:var(--ok)"></i>Đúng <b>${t.ok}</b></li>
            <li><i style="background:var(--bad)"></i>Sai <b>${t.bad}</b></li>
            ${t.skip ? `<li><i style="background:var(--skip)"></i>Chưa làm <b>${t.skip}</b></li>` : ''}
          </ul>
          <div class="actions">
            <button class="btn btn-primary" id="btn-redo" type="button">${ICON.redo}Làm lại bài này</button>
            ${next ? `<a class="btn" href="#/bai/${next.id}">${esc(next.kicker)} · ${esc(next.title)}${ICON.next}</a>` : ''}
            <a class="btn btn-ghost" href="#/">${ICON.list}Danh sách bài</a>
          </div>
        </section>
        ${missed.length ? `
          <section class="review" aria-labelledby="rv-title">
            <h2 id="rv-title">Xem lại ${missed.length} câu chưa đúng</h2>
            <p>Thứ tự A–D theo đúng lần làm vừa rồi.</p>
            <ol class="review-list">
              ${missed.map(n => {
                const q = byNum.get(n);
                return `<li class="review-item">
                  <div class="ri-meta">Câu ${att.qs.indexOf(n) + 1} · câu gốc ${q.num}</div>
                  <div class="ri-stem">${q.stem}</div>
                  <div class="ri-ans">
                    ${answerLine('mine', 'Bạn chọn', q, att.ans[n])}
                    ${answerLine('right', 'Đáp án', q, q.answer)}
                  </div>
                </li>`;
              }).join('')}
            </ol>
          </section>` : ''}
      </div>`;

    document.getElementById('btn-redo').addEventListener('click', () => {
      delete attempts[id];
      saveAttempts();
      go(`#/bai/${id}`);
    });
  }

  function renderEmpty(set) {
    quiz = null;
    $main.innerHTML = `
      <div class="page page-narrow enter">
        <div class="empty">
          <p class="eyebrow">${esc(set.kicker)}</p>
          <p style="margin-top:8px">Hiện chưa có câu nào làm sai để ôn.</p>
          <a class="btn btn-primary" href="#/">Về danh sách bài</a>
        </div>
      </div>`;
  }

  // ------------------------------------------------------------ routing
  function go(hash) {
    if (location.hash === hash) route();
    else location.hash = hash;
  }

  function route() {
    const [, view, id] = (location.hash || '#/').split('/');
    document.body.dataset.view = view === 'bai' && id ? 'quiz' : view || 'home';
    if (view === 'bai' && id) startQuiz(decodeURIComponent(id));
    else if (view === 'ket-qua' && id) renderResult(decodeURIComponent(id));
    else { quiz = null; renderHome(); }
    window.scrollTo(0, 0);
  }

  window.addEventListener('hashchange', route);

  // ------------------------------------------------------------ keyboard
  document.addEventListener('keydown', e => {
    if (!quiz || e.ctrlKey || e.metaKey || e.altKey) return;
    if (document.querySelector('dialog[open]')) return;
    const tag = e.target.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;
    const k = e.key.toLowerCase();
    const choice = '1234'.indexOf(k) >= 0 ? '1234'.indexOf(k) : 'abcd'.indexOf(k);
    if (k.length === 1 && choice >= 0) { e.preventDefault(); pick(choice); return; }
    if (k === 'arrowright') { e.preventDefault(); onNext(); }
    else if (k === 'arrowleft') { e.preventDefault(); goTo(quiz.att.idx - 1); }
    else if (k === 'enter' && tag !== 'BUTTON' && tag !== 'A') { e.preventDefault(); onNext(); }
  });

  // ------------------------------------------------------------ theme
  document.getElementById('theme-toggle').addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    store.set('theme', next);
  });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
    if (store.get('theme', null)) return;
    document.documentElement.dataset.theme = e.matches ? 'dark' : 'light';
  });

  route();
})();
