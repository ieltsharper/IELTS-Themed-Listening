# Reads the themed handout (28 Listening Section 2 units) into data/units.json and saves the map pictures to img/.
# Run: python -X utf8 -I _generator/parse_docx.py "<path to IELTS_Listening_Section2_Travel_Art_Museums.docx>"
# Every unit: title, theme, source, topic, question blocks (heading, instructions, items/options/boxes/pictures),
# transcript paragraphs as html (answers highlighted), the answer key and the notes under it.
import html
import io
import json
import pathlib
import re
import sys

import docx
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
e = html.escape
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def runs_html(p):
    out = []
    for r in p.runs:
        t = r.text
        if not t:
            continue
        hl = r.font.highlight_color is not None
        if r.bold and not hl and re.fullmatch(r"\s*\(\d+\)\s*", t):
            n = re.search(r"\d+", t).group(0)
            out.append(f'<span class="qm">{n}</span> ')
            continue
        s = e(t)
        if r.italic:
            s = f"<i>{s}</i>"
        if hl:
            s = f"<mark>{s}</mark>"
        out.append(s)
    h = "".join(out)
    return re.sub(r"</mark>(\s*)<mark>", r"\1", h).strip()


def image_of(p, d):
    rid = p._p.xpath(".//a:blip/@r:embed")
    if not rid:
        return None
    return d.part.related_parts[rid[0]].blob


def parse(path):
    d = docx.Document(path)
    units = []
    cur = None
    sec = None  # 'q' | 'tr' | 'key'
    block = None
    for el in d.element.body.iterchildren():
        if el.tag.endswith("}p"):
            p = Paragraph(el, d)
            t = p.text.strip()
            st = p.style.name
            m = re.match(r"UNIT (\d+) · (.+?) · SECTION 2$", t)
            if m:
                cur = {"n": int(m.group(1)), "theme": m.group(2).title().replace("&", "&"), "q": [], "tr": [], "trnote": "", "key": [], "keynotes": []}
                units.append(cur)
                sec = None
                continue
            if cur is None:
                continue
            if st == "Heading 1":
                cur["title"] = t
                continue
            if st == "Heading 2":
                if t.startswith("Question"):
                    sec = "q"
                    nums = [int(x) for x in re.findall(r"\d+", t)]
                    block = {"head": t, "from": nums[0], "to": nums[-1], "els": []}
                    cur["q"].append(block)
                elif t == "Transcript":
                    sec = "tr"
                elif t == "Answer Key":
                    sec = "key"
                continue
            if sec is None:
                if t.startswith("Source:"):
                    cur["source"] = t[len("Source:"):].strip()
                elif t.startswith("Topic:"):
                    cur["topic"] = t[len("Topic:"):].strip()
                continue
            if sec == "q":
                img = image_of(p, d)
                if img is not None:
                    name = f"u{cur['n']:02d}-map.webp"
                    im = Image.open(io.BytesIO(img)).convert("RGB")
                    if im.width > 1000:
                        im = im.resize((1000, round(im.height * 1000 / im.width)), Image.LANCZOS)
                    im.save(ROOT / "img" / name, "WEBP", quality=88)
                    block["els"].append({"t": "img", "file": name, "w": im.width, "h": im.height})
                    continue
                if not t:
                    continue
                mi = re.match(r"^(\d+)\s\s+(.*)$", t)
                mo = re.match(r"^([A-K])\s\s\s+(.*)$", t)
                if mi:
                    block["els"].append({"t": "item", "n": int(mi.group(1)), "text": mi.group(2).strip()})
                elif mo:
                    block["els"].append({"t": "opt", "l": mo.group(1), "text": mo.group(2).strip()})
                else:
                    block["els"].append({"t": "p", "text": t})
            elif sec == "tr":
                if not t:
                    continue
                if not cur["trnote"] and t.startswith("Answers are highlighted"):
                    cur["trnote"] = t
                else:
                    cur["tr"].append(runs_html(p))
            elif sec == "key":
                if t:
                    cur["keynotes"].append(t)
        elif el.tag.endswith("}tbl"):
            tb = Table(el, d)
            if cur is None:
                continue
            if sec == "q":
                cell = tb.rows[0].cells[0]
                lines = [x for x in (c.text.strip() for c in cell.paragraphs) if x]
                lists = []
                for inner in cell.tables:  # a word list drawn as a table inside the box
                    words = [p.text.strip() for c in inner.rows[0].cells for p in c.paragraphs if p.text.strip()]
                    if words[0] == "Box" and "Word list" in lines:
                        lines.remove("Word list")
                        words[0] = "Word list"
                    lists.append({"t": "box", "lines": words})
                while lists and lines and lines[-1] == "↓":  # the arrow only led to the word list
                    lines.pop()
                block["els"] += lists  # above the chart, where a word can be dragged from
                block["els"].append({"t": "box", "lines": lines})
            elif sec == "key":
                for r in tb.rows[1:]:
                    c = [x.text.strip() for x in r.cells]
                    cur["key"].append({"n": int(c[0]), "ans": c[1], "ev": c[2] if len(c) > 2 else ""})
    return units


if __name__ == "__main__":
    units = parse(sys.argv[1])
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "units.json").write_text(json.dumps(units, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(units), "units;", sum(len(u["tr"]) for u in units), "transcript paragraphs;",
          sum(1 for u in units for b in u["q"] for x in b["els"] if x["t"] == "img"), "pictures")
    for u in units:
        nums = sorted(k["n"] for k in u["key"])
        assert nums == list(range(11, 21)), (u["n"], nums)
