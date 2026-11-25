// Themed Listening Section 2 page: the answers are typed or chosen inside the questions (build.py makes the
// controls); this marks them against the key in <script id="test" type="application/json"> (lenient: capitals,
// plurals, optional words, alternatives, "either order" groups), shows the score, opens the transcript and keeps
// the work in this browser. A signed-in portal student's score also goes into their Listening progress.
(function () {
  const data = JSON.parse(document.getElementById('test').textContent);
  const storeKey = 'ih-themed-l2:' + String(data.n).padStart(2, '0');
  const TOTAL = data.key.length;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  // ---- Key -> things to compare with
  const isLetter = (s) => /^[A-T]$/.test(s);
  const groupLetters = {}; // group id -> letters that are right, in any order
  for (const k of data.key) {
    if (k.grp === undefined) continue;
    const set = groupLetters[k.grp] || (groupLetters[k.grp] = new Set());
    const m = k.ans.replace(/\(.*?\)/g, '').match(/\b[A-I]\b/g);
    if (m) m.forEach((l) => set.add(l));
  }
  const letterQuestion = (k) => isLetter(k.ans) || (k.grp !== undefined && groupLetters[k.grp].size > 0);

  const norm = (s) => {
    const t = String(s)
      .toLowerCase()
      .replace(/&/g, ' and ')
      .replace(/[£$€%]/g, '')
      .replace(/(\d),(?=\d{3}\b)/g, '$1')
      .replace(/(\d)\s*(st|nd|rd|th)\b/g, '$1')
      .replace(/[^a-z0-9.:\s]+/g, ' ')
      .replace(/(?<!\d)\.|\.(?!\d)/g, ' ');
    let words = t.split(/\s+/).filter(Boolean);
    words = words.filter((w, i) => !(i === 0 && /^(the|a|an)$/.test(w)));
    words = words.map((w) => (w.length > 3 && w.endsWith('s') ? w.slice(0, -1) : w));
    return words.sort().join(' ');
  };
  const expand = (s) => {
    const m = s.match(/\(([^)]*)\)/);
    if (!m) return [s];
    return [...expand(s.replace(m[0], '')), ...expand(s.replace(m[0], m[1]))];
  };
  const acceptable = (ans) =>
    new Set(
      ans
        .split(/\s+\/\s+|(?<!\d)\/|\/(?!\d)/) // "two/2" is two answers; "1/2" is one
        .flatMap((alt) => expand(alt.replace(/\(any order\)/i, '')))
        .map(norm)
        .filter(Boolean),
    );
  const accepted = {};
  for (const k of data.key) if (!letterQuestion(k)) accepted[k.n] = acceptable(k.ans);

  // ---- The answer controls sit inside the questions (build.py puts them there); this finds them.
  // ctl[n] = { get(): the answer, set(v), fb: where the marking goes, paint(state, keyLetter), reset() }
  //   - a text box or a drop-down:  data-q="n" inside a [data-w="n"] wrapper
  //   - one of several radio buttons: data-q="n" on each, inside a [data-w] wrapper
  //   - a choose-TWO/THREE group of check boxes: <ul data-nums="21,22">. The ticked letters, in alphabetical
  //     order, are the answers of those numbers (marking accepts any order, like the key).
  const book = $('qbook');
  const ctl = {};
  const groups = [];
  const paintEl = (el, state) => {
    el.classList.toggle('correct', state === 'ok');
    el.classList.toggle('incorrect', state === 'bad');
  };
  const addCtl = (n, c) => {
    c.fb.textContent = '';
    c.reset = () => {
      c.paint(null);
      c.fb.textContent = '';
      c.fb.classList.remove('ok', 'bad');
    };
    ctl[n] = c;
  };
  for (const el of book.querySelectorAll('input[type=text][data-q], select[data-q]')) {
    const wrap = el.closest('[data-w]');
    addCtl(+el.dataset.q, {
      fb: wrap.querySelector('.fb'),
      get: () => el.value.trim(),
      set: (v) => {
        el.value = v;
      },
      paint: (state) => paintEl(wrap, state),
    });
  }
  const radios = {};
  for (const el of book.querySelectorAll('input[type=radio][data-q]')) (radios[el.dataset.q] = radios[el.dataset.q] || []).push(el);
  for (const q of Object.keys(radios)) {
    const list = radios[q];
    const wrap = list[0].closest('[data-w]');
    addCtl(+q, {
      fb: wrap.querySelector('.fb'),
      get: () => (list.find((r) => r.checked) || { value: '' }).value,
      set: (v) => list.forEach((r) => (r.checked = r.value === v)),
      paint: (state, keyLetter) => {
        paintEl(wrap, state);
        for (const r of list) {
          const li = r.closest('li');
          paintEl(li, r.checked ? state : null);
          li.classList.toggle('key', Boolean(keyLetter) && state === 'bad' && r.value === keyLetter);
        }
      },
    });
  }
  for (const ul of book.querySelectorAll('ul[data-nums]')) {
    const nums = ul.dataset.nums.split(',').map(Number);
    const wrap = ul.closest('[data-w]');
    const boxes = [...ul.querySelectorAll('input[type=checkbox]')];
    const ticked = () => boxes.filter((b) => b.checked).map((b) => b.value).sort();
    const clearMarks = () => boxes.forEach((b) => paintEl(b.closest('li'), null));
    groups.push({ nums, boxes });
    nums.forEach((n, i) => {
      addCtl(n, {
        fb: wrap.querySelector('[data-fb="' + n + '"]'),
        letter: true,
        get: () => ticked()[i] || '',
        set: () => {}, // the whole group is set below
        paint: (state) => {
          if (state === null) return clearMarks();
          const b = boxes.find((x) => x.checked && x.value === ticked()[i]);
          if (b) paintEl(b.closest('li'), state);
        },
      });
    });
  }
  for (const k of data.key) if (!ctl[k.n]) throw new Error('No answer control for question ' + k.n);
  const field = (n) => ctl[n];

  // ---- Saved work
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem(storeKey) || '{}') || {};
  } catch (e) {
    saved = {};
  }
  const savedAnswers = saved.a || {};
  for (const k of data.key) if (savedAnswers[k.n]) field(k.n).set(savedAnswers[k.n]);
  for (const g of groups) {
    const want = new Set(g.nums.map((n) => savedAnswers[n]).filter(Boolean));
    for (const b of g.boxes) b.checked = want.has(b.value);
  }
  let own = new Set(saved.own || []);
  let lastResult = saved.r || null;
  let showKey = false;
  const persist = () => {
    const a = {};
    for (const k of data.key) a[k.n] = field(k.n).get();
    try {
      localStorage.setItem(storeKey, JSON.stringify({ a, own: [...own], r: lastResult }));
    } catch (e) {
      /* private mode: answers just are not kept */
    }
  };

  // ---- Marking
  const keyText = (k) => k.ans.replace(/\s*\(any order\)/i, '');
  const mark = () => {
    const ok = {};
    const left = {};
    for (const k of data.key) {
      const v = field(k.n).get();
      if (!v) {
        ok[k.n] = false;
      } else if (letterQuestion(k)) {
        if (k.grp !== undefined) {
          const set = left[k.grp] || (left[k.grp] = new Set(groupLetters[k.grp]));
          ok[k.n] = set.has(v);
          if (ok[k.n]) set.delete(v);
        } else {
          ok[k.n] = v === k.ans;
        }
      } else {
        ok[k.n] = accepted[k.n].has(norm(v));
      }
    }
    return ok;
  };
  const openTapescript = () => {
    if (!data.tapescript) return;
    const card = $('tape-card'); // (a page cached from before the card was hidden has none)
    if (card) card.hidden = false;
  };


  // ---- Saving the result. A signed-in student's score goes into their Listening progress (the portal and
  // these pages share one website, so the portal sign-in is readable here); checking the same unit again the
  // same day updates that entry. Only the score is sent, never the answers. Anyone else just keeps the
  // result in this browser.
  const API_URL = 'https://script.google.com/macros/s/AKfycbwKm1zvqca2-WO20f49M4mNW2qn9Aq4uxJZ3_bnQrErWPL5TN4jHycXZUQBDJ1W7wWg/exec';
  const PORTAL = 'https://ieltsharper.github.io/portal/';
  const note = $('portal-note');
  const portalToken = () => {
    try {
      return localStorage.getItem('portal.session');
    } catch (e) {
      return null;
    }
  };
  const say = (html) => {
    note.hidden = !html;
    note.innerHTML = html || '';
  };

  let sending = false;
  let again = null;
  const logToPortal = (score) => {
    const tok = portalToken();
    if (!tok) {
      say('Your score is kept in this browser. <a href="' + PORTAL + '" target="_blank" rel="noopener">Sign in to the portal</a>, then check again to save it to your Listening progress.');
      return;
    }
    if (sending) {
      again = score;
      return;
    }
    sending = true;
    say('Saving to your portal…');
    fetch(API_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify({ action: 'listening.result', token: tok, payload: { test: data.n, set: 'themed', correct: score } }),
      redirect: 'follow',
      credentials: 'omit',
    })
      .then((r) => r.json())
      .then((env) => {
        if (env.ok) say('✓ Saved to your portal <a href="' + PORTAL + '" target="_blank" rel="noopener">Listening progress</a> (' + score + ' / ' + TOTAL + ', Section 2; you can change the minutes there).');
        else if (env.error.code === 'forbidden' && env.error.details && env.error.details.reason === 'day_locked') say('');
        else if (env.error.code === 'unauthorized') say('Your portal sign-in has ended. <a href="' + PORTAL + '" target="_blank" rel="noopener">Sign in again</a>, then check your answers again.');
        else if (env.error.code === 'forbidden') say(''); // a teacher account: nothing to log
        else say('Could not save to the portal: ' + esc(env.error.message));
      })
      .catch(() => say('Could not reach the portal, so this result was not saved there. Check your answers again later.'))
      .then(() => {
        sending = false;
        if (again !== null) {
          const s = again;
          again = null;
          logToPortal(s);
        }
      });
  };

  const render = () => {
    const ok = mark();
    let score = 0;
    for (const k of data.key) {
      const c = field(k.n);
      const v = c.get();
      const good = ok[k.n] || own.has(k.n);
      if (good) {
        score++;
      }
      c.paint(good ? 'ok' : 'bad', showKey ? k.ans.replace(/\s*\(any order\)/i, '') : null);
      let text = good ? (ok[k.n] ? '✓ Correct' : '✓ Marked as correct by you') : v ? '✗ Not matching the key' : '✗ No answer';
      if (!good && showKey) text += ' · Key: ' + keyText(k);
      if (c.letter && v) text = v + ': ' + text; // a choose-TWO/THREE group: say which letter this is about
      c.fb.textContent = '';
      c.fb.classList.toggle('ok', good);
      c.fb.classList.toggle('bad', !good);
      c.fb.appendChild(document.createTextNode(text));
      if (!ok[k.n] && v) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'own';
        btn.textContent = own.has(k.n) ? 'Undo: my answer is also right' : 'My answer is also right';
        btn.addEventListener('click', () => {
          if (own.has(k.n)) own.delete(k.n);
          else own.add(k.n);
          render();
        });
        c.fb.appendChild(btn);
      }
    }
    const box = $('result');
    box.hidden = false;
    box.innerHTML =
      'Score: <strong>' + score + ' / ' + TOTAL + '</strong>';
    openTapescript();
    lastResult = { score };
    persist();
    if (data.key.some((k) => field(k.n).get())) logToPortal(score);
  };

  $('btn-check').addEventListener('click', render);
  $('btn-answers').addEventListener('click', () => {
    showKey = true;
    render();
  });
  $('btn-reset').addEventListener('click', () => {
    if (!confirm('Clear all your answers for this test?')) return;
    for (const k of data.key) {
      field(k.n).set('');
      field(k.n).reset();
    }
    for (const g of groups) for (const b of g.boxes) b.checked = false;
    own = new Set();
    lastResult = null;
    showKey = false;
    $('result').hidden = true;
    try {
      localStorage.removeItem(storeKey);
    } catch (e) {
      /* nothing to remove */
    }
  });
  // Changing an answer clears the marking of that question (of the whole group, for check boxes) and keeps the work.
  book.addEventListener('input', (e) => {
    const t = e.target;
    let nums;
    const group = t.closest('[data-nums]');
    if (group) {
      nums = group.dataset.nums.split(',').map(Number);
      if (group.querySelectorAll('input:checked').length > nums.length) {
        t.checked = false; // choose TWO means two: the extra tick does not stick
        return;
      }
    } else if (t.dataset.q) {
      nums = [+t.dataset.q];
    } else {
      return;
    }
    for (const n of nums) {
      field(n).reset();
      own.delete(n);
    }
    persist();
  });

  // ---- Tapescript
  const tape = $('tape-body');
  if (data.tapescript) {
    tape.innerHTML = data.tapescript.map((p) => '<p>' + p + '</p>').join(''); // html made by build.py: answers in <mark>
    $('btn-tape').addEventListener('click', () => {
      const show = tape.hidden;
      tape.hidden = !show;
      $('btn-tape').textContent = show ? 'Hide transcript' : 'Show transcript';
    });
  }

  // A student who already checked this test sees the earlier result straight away.
  if (lastResult) {
    openTapescript();
    const box = $('result');
    box.hidden = false;
    box.innerHTML =
      'Last result: <strong>' + lastResult.score + ' / ' + TOTAL + '</strong> · press <strong>Check answers</strong> to see the marks again.';
  }
})();
