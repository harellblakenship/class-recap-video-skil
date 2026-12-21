# Mine a courseware .pptx: per-slide text (including text that only appears on click), hidden slides,
# click-animation order, speaker notes, and which media (pictures, audio, video) each slide uses.
# Usage: python3 -I pptx_extract.py lesson.pptx OUTDIR [first-last]
#   -> OUTDIR/x/ (unzipped pptx; pictures in x/ppt/media/), OUTDIR/ppt_outline.md (read this before writing the script)
# Thumbnails (optional, slow on big decks):
#   soffice --headless --convert-to pdf --outdir OUTDIR lesson.pptx && pdftoppm -r 40 -png -f A -l B OUTDIR/lesson.pdf OUTDIR/thumb
import sys, os, re, zipfile, xml.etree.ElementTree as ET
src, out = sys.argv[1], sys.argv[2].rstrip('/') + '/'
rng = sys.argv[3] if len(sys.argv) > 3 else None
os.makedirs(out, exist_ok=True); X = out + 'x/'
if not os.path.exists(X + 'ppt/presentation.xml'): zipfile.ZipFile(src).extractall(X)
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main', 'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
RID = '{%s}id' % NS['r']; REMB = '{%s}embed' % NS['r']; RLINK = '{%s}link' % NS['r']
pres = ET.parse(X + 'ppt/presentation.xml').getroot()
prel = {r.get('Id'): r.get('Target') for r in ET.parse(X + 'ppt/_rels/presentation.xml.rels').getroot()}
order = [prel[s.get(RID)] for s in pres.find('p:sldIdLst', NS)]
lo, hi = (int(v) for v in rng.split('-')) if rng else (1, len(order))
def rels(path):
    f = os.path.join(os.path.dirname(path), '_rels', os.path.basename(path) + '.rels')
    if not os.path.exists(f): return {}
    return {r.get('Id'): (r.get('Target'), r.get('Type').rsplit('/', 1)[-1]) for r in ET.parse(f).getroot()}
md = [f"# {os.path.basename(src)}: slides {lo}-{hi} of {len(order)}", ""]
for n, tgt in enumerate(order, 1):
    if not lo <= n <= hi: continue
    path = X + 'ppt/' + tgt; root = ET.parse(path).getroot(); rl = rels(path)
    hidden = root.get('show') == '0'
    shapes = {}
    for sp in root.iter():
        if sp.tag.endswith('}sp') or sp.tag.endswith('}pic'):
            nv = sp.find('.//p:cNvPr', NS)
            if nv is None: continue
            txt = ' / '.join(''.join(t.text or '' for t in p.iter('{%s}t' % NS['a'])).strip() for p in sp.iter('{%s}p' % NS['a']))
            txt = re.sub(r'( / )+', ' / ', txt).strip(' /')
            media = [rl.get(b.get(REMB) or b.get(RLINK), ('?', ''))[0].split('/')[-1] for b in sp.iter() if b.get(REMB) or b.get(RLINK)]
            shapes[nv.get('id')] = (nv.get('name'), txt, media)
    anim = []  # shape ids in click/animation order (entrance, emphasis, exit)
    tm = root.find('p:timing', NS)
    if tm is not None:
        for e in tm.iter():
            if e.tag.endswith('}spTgt'):
                sid = e.get('spid')
                if sid not in anim: anim.append(sid)
    notes = ''
    for rid, (t, typ) in rl.items():
        if typ == 'notesSlide':
            nr = ET.parse(os.path.normpath(os.path.join(os.path.dirname(path), t))).getroot()
            notes = ' '.join(x.text or '' for x in nr.iter('{%s}t' % NS['a'])).strip()
    media = sorted({t.split('/')[-1] for t, typ in rl.values() if typ in ('image', 'video', 'audio', 'media')})
    md.append(f"## Slide {n}{'  (HIDDEN - skip unless asked)' if hidden else ''}")
    for sid, (name, txt, med) in shapes.items():
        if not txt and not med: continue
        tag = f" [click {anim.index(sid) + 1}]" if sid in anim else ''
        md.append(f"- {txt or '(picture)'}{tag}" + (f"  <{', '.join(med)}>" if med else ''))
    if media: md.append(f"- media: {', '.join(media)}")
    if notes: md.append(f"- notes: {notes}")
    md.append('')
open(out + 'ppt_outline.md', 'w').write('\n'.join(md))
print('wrote', out + 'ppt_outline.md', '| slides', lo, '-', hi, '| media dir', X + 'ppt/media/')
