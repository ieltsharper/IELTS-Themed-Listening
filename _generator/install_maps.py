"""Replace the map pictures with the cleaned versions (png from _scratch) and update sizes in units.json.
Run after parse_docx.py if that is ever re-run: python -X utf8 -I _generator/install_maps.py <folder-with-uNN-map.png>"""
import json, sys, pathlib
from PIL import Image
src = pathlib.Path(sys.argv[1]); root = pathlib.Path(__file__).resolve().parent.parent
data = json.loads((root/'data/units.json').read_text(encoding='utf8'))
def walk(o):
    if isinstance(o, dict):
        if o.get('t') == 'img': yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)
for x in walk(data):
    n = x['file'][:3]; png = src/f'{n}-map.png'
    if n == 'u10' or not png.exists(): continue
    im = Image.open(png).convert('RGB')
    if im.width > 1200: im = im.resize((1200, round(im.height*1200/im.width)), Image.LANCZOS)
    im.save(root/'img'/x['file'], 'WEBP', quality=90, method=6)
    x['w'], x['h'] = im.size; print(x['file'], im.size)
(root/'data/units.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf8')
