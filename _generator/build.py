# Builds index.html and unit-01.html ... unit-28.html from data/units.json (made by parse_docx.py).
# data/extra.json (optional) holds what the handout lacks for some units: {"20": {"key": {"11": "ans", ...},
# "transcript": ["paragraph", ...], "notes": ["..."]}}. Run: python -X utf8 -I _generator/build.py
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
UNITS = json.loads((ROOT / "data" / "units.json").read_text(encoding="utf-8"))
EXTRA_FILE = ROOT / "data" / "extra.json"
EXTRA = json.loads(EXTRA_FILE.read_text(encoding="utf-8")) if EXTRA_FILE.exists() else {}
e = html.escape
SPELL = 'autocomplete="off" autocapitalize="off" spellcheck="false"'
GAPS = re.compile(r"(\d+)\s*[….]{3,}")
INST = re.compile(r"^(Choose|Write|Complete|Label|Which|What|Below|The map|Match|Select|Where|Who)\b")

TOPBAR = """<nav class="topbar" aria-label="IELTS Harper">
  <div class="topbar-inner">
    <a class="topbar-link" href="https://ieltsharper.github.io/portal/" aria-label="Back to the portal" title="Back to the portal">&larr;</a>
    <a class="brand" href="https://ieltsharper.github.io/portal/"><span class="brand-mark" aria-hidden="true">IH</span>IELTS Harper Portal</a>
    {extra}
  </div>
</nav>"""
HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="stylesheet" href="theme.css">
  <link rel="stylesheet" href="test.css">
  <link rel="stylesheet" href="ih-annotate.css">
</head>
<body>
"""


def key_of(u):
    """{n: {"ans", "grp"?}}: the handout's key, with data/extra.json filling units that have none."""
    x = EXTRA.get(str(u["n"]), {})
    key = {}
    for k in u["key"]:
        ans = x.get("key", {}).get(str(k["n"]), k["ans"])
        key[k["n"]] = {"n": k["n"], "ans": ans}
    return key


def letter_q(k):
    return bool(re.fullmatch(r"[A-T]", k["ans"].strip())) or (k.get("grp") is not None and bool(re.search(r"\b[A-T]\b", k["ans"])))


def gapfield(n, key, top, badge=True):
    num = f'<span class="gn">{n}</span>' if badge else ""
    if letter_q(key[n]):
        opts = "".join(f"<option>{chr(c)}</option>" for c in range(ord("A"), ord(top) + 1))
        ctl = f'<select class="gap-sel" data-q="{n}" aria-label="Answer {n}"><option value="">–</option>{opts}</select>'
    else:
        ctl = f'<input type="text" class="gap-in" data-q="{n}" {SPELL} aria-label="Answer {n}">'
    return f'<span class="gapfield" data-w="{n}">{num}{ctl}<span class="fb" data-fb="{n}"></span></span>'


def top_letter(text, key, nums, box_letters=()):
    top = "A"
    m = re.search(r"\bA\s*(?:-|–|—|to)\s*([A-T])\b", text)
    if m:
        top = m.group(1)
    for n in nums:
        for l in re.findall(r"\b[A-T]\b", key[n]["ans"]):
            top = max(top, l)
    for l in box_letters:
        top = max(top, l)
    return top


def options(lis, kind, name, n=None):
    inputs = {"radio": f'type="radio" name="{name}"', "checkbox": f'type="checkbox" name="{name}"'}[kind]
    q = f' data-q="{n}"' if kind == "radio" else ""
    return "".join(f'<li><label><input {inputs} value="{l}"{q}><b>{l}</b>{e(txt)}</label></li>' for l, txt in lis)


def render_block(u, b, key, groups):
    """One 'Questions x–y' block -> html. Radio groups, check-box groups, gaps in notes, drop-downs for letters."""
    els = b["els"]
    nums_all = list(range(b["from"], b["to"] + 1))
    inst, out = [], []
    seen_body = False
    box_letters = []
    inst_text = " ".join(x["text"] for x in els if x["t"] == "p" and not GAPS.search(x["text"]))
    for x in els:
        if x["t"] == "box" and not any("…" in l for l in x["lines"]):
            box_letters += [m.group(1) for l in x["lines"] if (m := re.match(r"^([A-T])\s+", l))]
    top = top_letter(inst_text, key, nums_all, box_letters)
    i = 0
    while i < len(els):
        x = els[i]
        t = x["t"]
        if t == "p":
            m = GAPS.search(x["text"])
            if m:  # a sentence with gaps
                seen_body = True
                body = e(x["text"])
                body = GAPS.sub(lambda mm: gapfield(int(mm.group(1)), key, top), body)
                out.append(f'<p class="q sentence">{body}</p>')
            elif not seen_body and not out and (INST.match(x["text"]) or re.search(r"[.?!:]$", x["text"])):
                inst.append(x["text"])
            elif len(x["text"]) < 70 and not re.search(r"[.?!]$", x["text"]) and not INST.match(x["text"]):
                out.append(f'<p class="qtitle">{e(x["text"])}</p>')
            else:
                inst.append(x["text"])
            i += 1
        elif t == "item":
            seen_body = True
            n = x["n"]
            j = i + 1
            lis = []
            while j < len(els) and els[j]["t"] == "opt":
                lis.append((els[j]["l"], els[j]["text"]))
                j += 1
            if lis:
                head = f'<p class="q"><span class="qn">{n}</span>{e(x["text"])}</p>'
                out.append(
                    f'<div class="qwrap" data-w="{n}">{head}<ul class="opts">{options(lis, "radio", f"q{n}", n)}</ul>'
                    f'<span class="fb" data-fb="{n}"></span></div>'
                )
            else:
                text = re.sub(r"\s*[….]{3,}\s*$", "", x["text"])
                out.append(f'<p class="q item"><span class="qn">{n}</span>{e(text)} {gapfield(n, key, top, badge=False)}</p>')
            i = j
        elif t == "opt":
            seen_body = True
            lis = []
            while i < len(els) and els[i]["t"] == "opt":
                lis.append((els[i]["l"], els[i]["text"]))
                i += 1
            nums = nums_all
            for n in nums:
                key[n]["grp"] = nums[0]
            groups.append(nums)
            fbs = "".join(f'<span class="fb" data-fb="{n}"></span>' for n in nums)
            out.append(
                f'<div class="qwrap" data-w="{nums[0]}"><ul class="opts" data-nums="{",".join(map(str, nums))}">'
                f'{options(lis, "checkbox", f"g{nums[0]}")}</ul><div class="fbs">{fbs}</div></div>'
            )
        elif t == "box":
            seen_body = True
            lines = x["lines"]
            if any("…" in l for l in lines):  # notes / flow chart with gaps
                rows = []
                for k, l in enumerate(lines):
                    if re.fullmatch(r"[↓↑→]+", l.strip()):
                        rows.append('<p class="arrow" aria-hidden="true">↓</p>')
                        continue
                    body = GAPS.sub(lambda mm: gapfield(int(mm.group(1)), key, top), e(l))
                    cls = "qtitle" if k == 0 and not GAPS.search(l) and len(l) < 70 else "note"
                    rows.append(f'<p class="{cls}">{body}</p>')
                out.append(f'<div class="qnotes">{"".join(rows)}</div>')
            else:  # a box of lettered choices to pick from
                head, lis = None, []
                for l in lines:
                    m = re.match(r"^([A-T])\s+(.*)$", l)
                    if m:
                        lis.append(f"<li><b>{m.group(1)}</b>{e(m.group(2))}</li>")
                    elif head is None:
                        head = l
                    else:
                        lis.append(f"<li>{e(l)}</li>")
                h = f'<p class="qtitle">{e(head)}</p>' if head else ""
                # "legend" lets the portal's drag and drop use the box of a completion question
                cls = ' class="legend"' if re.search("complet", inst_text, re.I) else ""
                out.append(f'<div class="optbox">{h}<ul{cls}>{"".join(lis)}</ul></div>')
            i += 1
        elif t == "img":
            seen_body = True
            out.append(
                f'<div class="qpic"><a class="paper" href="img/{x["file"]}" target="_blank" rel="noopener">'
                f'<img src="img/{x["file"]}" width="{x["w"]}" height="{x["h"]}" alt="Map or plan for {e(b["head"])}"></a></div>'
            )
            i += 1
    rng = b["head"]
    ins = "".join(f'<p class="qinst">{e(s)}</p>' for s in inst)
    return f'<div class="qblock"><h4>{e(rng)}</h4>{ins}<div class="qbody">{"".join(out)}</div></div>'


def short_source(s):
    return re.split(r"\s+\(", s, 1)[0].replace("ACTUAL TEST", "Actual Test").strip()


def unit_page(u):
    n = u["n"]
    x = EXTRA.get(str(n), {})
    key = key_of(u)
    groups = []
    blocks = "\n".join(render_block(u, b, key, groups) for b in u["q"])
    # a drop-down needs to know the key is a letter; groups were marked while rendering, so render again
    blocks = "\n".join(render_block(u, b, key, groups) for b in u["q"])
    keylist = [key[k] for k in sorted(key)]
    tr = x.get("transcript") or u["tr"]
    data = {"n": n, "key": keylist, "tapescript": tr}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    notes = ([u["trnote"]] if u["trnote"] else []) + u["keynotes"] + x.get("notes", [])
    notes_html = (
        '<details class="notes"><summary>Notes on this unit&rsquo;s key and transcript</summary>'
        + "".join(f"<p>{e(t)}</p>" for t in notes)
        + "</details>"
        if notes
        else ""
    )
    prev_link = f'<a class="topbar-link" href="unit-{n - 1:02d}.html">&larr; Unit {n - 1}</a>\n    ' if n > 1 else ""
    next_link = f'<a class="topbar-link" href="unit-{n + 1:02d}.html">Unit {n + 1} &rarr;</a>\n    ' if n < len(UNITS) else ""
    extra = '<a class="topbar-link" href="./">All units</a>\n    ' + prev_link + next_link
    warn = ""
    if x.get("warn"):
        warn = f'<p class="plain hint warn">{e(x["warn"])}</p>'
    return (
        HEAD.format(title=e(f"{u['title']} – Listening Section 2 – IELTS Harper"))
        + TOPBAR.format(extra=extra)
        + f"""
<main class="container">
  <header>
    <h1>{e(u["title"])}</h1>
    <p class="meta">Unit {n} &middot; {e(u["theme"])} &middot; Listening Section 2 &middot; Questions 11–20</p>
    <div class="instructions">
      <p>{e(u.get("topic", ""))}</p>
      Listen to the recording and answer in the questions themselves: type in the gaps, choose a letter, or tick the
      boxes. In the exam you hear a section <strong>once</strong>, so try a first listen without pausing. Then press
      <strong>Check answers</strong> to see your score, and read the transcript to see where each answer came from.
      <p class="src">Source: {e(short_source(u["source"]))}</p>
    </div>
  </header>

  <section class="card" aria-labelledby="q-title">
    <h2 class="section-title" id="q-title">Listening and questions</h2>
    <div class="track"><audio controls preload="none" src="audio/unit-{n:02d}.mp3" aria-label="Recording: {e(u["title"])}"></audio></div>
    {warn}
    <div class="qbook" id="qbook">
{blocks}
    </div>
  </section>

  <section class="card" aria-labelledby="sheet-title">
    <h2 class="section-title" id="sheet-title">Check your answers</h2>
    <div class="controls">
      <button type="button" class="btn-check" id="btn-check">Check answers</button>
      <button type="button" id="btn-answers">Show answers</button>
      <button type="button" class="btn-reset" id="btn-reset">Clear all</button>
    </div>
    <div class="result" id="result" aria-live="polite" hidden></div>
    <p class="plain portal-note" id="portal-note" aria-live="polite" hidden></p>
    <p class="plain hint">Marking ignores capital letters and accepts plurals and the usual alternative answers. If your answer is right but not accepted, press <em>My answer is also right</em> under it.</p>
  </section>

  <section class="card tapescript" id="tape-card" aria-labelledby="t-title" hidden>
    <h2 class="section-title" id="t-title">Transcript</h2>
    <p class="plain hint">The answers are highlighted, with the question number before each.</p>
    <button type="button" id="btn-tape">Show transcript</button>
    <div id="tape-body" hidden></div>
    {notes_html}
  </section>
</main>

<script id="test" type="application/json">{blob}</script>
<script src="test.js"></script>
<script src="ih-annotate.js" data-roots=".qblock, #tape-body" data-skip=".fb, .fbs, .gn, .sec-score"></script>
</body>
</html>
"""
    )


def index():
    def group(theme):
        rows = "\n".join(
            f'    <li><a href="unit-{u["n"]:02d}.html" data-unit="{u["n"]:02d}">{u["n"]}. {e(u["title"])}'
            f'<span class="meta-inline">{e(short_source(u["source"]))} &middot; 10 questions'
            f'<span class="done" data-result></span></span></a></li>'
            for u in UNITS
            if u["theme"] == theme
        )
        return f'  <h2 class="group-title">{e(theme)}</h2>\n  <ul class="menu-list">\n{rows}\n  </ul>\n'

    themes = []
    for u in UNITS:
        if u["theme"] not in themes:
            themes.append(u["theme"])
    script = """
<script>
// Shows the score each student saved in this browser next to the unit.
for (const a of document.querySelectorAll('a[data-unit]')) {
  try {
    const saved = JSON.parse(localStorage.getItem('ih-themed-l2:' + a.dataset.unit) || 'null');
    if (saved && saved.r) a.querySelector('[data-result]').textContent = ' · ' + saved.r.score + ' / 10';
  } catch (e) {
    /* no saved result */
  }
}
</script>
"""
    return (
        HEAD.format(title="IELTS Listening Section 2 by theme – IELTS Harper")
        + TOPBAR.format(extra="")
        + f"""
<main class="container">
  <header>
    <h1>IELTS Listening Section 2: Themed Practice</h1>
    <div class="summary">{len(UNITS)} Section 2 talks from the Actual Tests, grouped by theme, with the recording, self-marking questions and a highlighted transcript</div>
    <div class="instructions">
      Choose a unit. Listen to the recording and answer in the questions, then check your answers to see your score
      and read the transcript. Your answers are kept in this browser.
    </div>
  </header>

{"".join(group(t) for t in themes)}</main>
{script}</body>
</html>
"""
    )


def main():
    for u in UNITS:
        (ROOT / f"unit-{u['n']:02d}.html").write_text(unit_page(u), encoding="utf-8", newline="\n")
    (ROOT / "index.html").write_text(index(), encoding="utf-8", newline="\n")
    print(f"Built index.html and {len(UNITS)} unit pages.")


main()
