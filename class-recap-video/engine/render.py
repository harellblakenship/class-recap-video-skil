# Generic animated-board renderer for kids' English lesson videos (1920x1080, 25 fps).
# Usage (run from anywhere; the project folder is the parent of this engine/ folder, or $ROOT):
#   python3 render.py info                 -> total length + scene list
#   python3 render.py stills 12.5,60,300   -> JPEG stills into ROOT/stills/
#   python3 render.py video out.mp4        -> full render (4 processes) + audio mix
# Inputs: lesson.py (spec), ROOT/aud/best/<id>.wav (picked TTS takes), ROOT/img/<name>.png (pictures),
#         ROOT/clips/<name>.mkv (story clips with audio, see make_clips in SKILL), ROOT/fonts/Andika-Bold.woff
import sys, os, math, re, subprocess, json
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import lesson
ROOT = os.environ.get('ROOT', os.path.dirname(HERE)).rstrip('/') + '/'
W, H, FPS, SR = 1920, 1080, 25, 44100
AUD = os.environ.get('AUD', ROOT + 'aud/best/'); IMG = ROOT + 'img/'; CLIPS = ROOT + 'clips/'
FA = ROOT + 'fonts/Andika-Bold.woff'; FEMO = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'
FI = '/usr/share/fonts/opentype/inter/Inter-Black.otf'
_f = {}
def font(path, sz):
    k = (path, sz)
    if k not in _f: _f[k] = ImageFont.truetype(path, sz)
    return _f[k]
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def back(x):
    x = min(1, max(0, x)); c1 = 1.70158; c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def rgba(im): return np.ascontiguousarray(np.asarray(im.convert('RGBA')))
_e = {}
def emoji(e, size):
    k = (e, size)
    if k not in _e:
        im = Image.new('RGBA', (220, 180), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((110, 90), e, font=font(FEMO, 109), embedded_color=True, anchor='mm')
        im = im.crop(im.getbbox()); s = size / max(im.size)
        _e[k] = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    return _e[k]
C = dict(purple=(92, 60, 190), pink=(236, 64, 140), blue=(30, 120, 220), green=(30, 160, 80), red=(222, 38, 48),
         orange=(255, 130, 20), ink=(45, 35, 95), cyan=(150, 235, 245), yellow=(255, 236, 150))
STY = {'n': C['ink'], 'k': C['pink'], 'b': C['blue'], 'g': C['green'], 'x': C['red']}

# ---------------- compositing ----------------
def blend(frame, spr, cx, cy, scale=1.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01: return
    s = spr
    if abs(scale - 1) > 0.005:
        h, w = s.shape[:2]; s = cv2.resize(s, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = s.shape[:2]; x0 = int(cx - w / 2); y0 = int(cy - h / 2)
    fx0, fy0 = max(0, x0), max(0, y0); fx1, fy1 = min(W, x0 + w), min(H, y0 + h)
    if fx1 <= fx0 or fy1 <= fy0: return
    sp = s[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = sp[:, :, 3:4].astype(np.float32) * (alpha / 255.0)
    roi = frame[fy0:fy1, fx0:fx1]
    roi[:] = (roi * (1 - a) + sp[:, :, :3] * a).astype(np.uint8)

# ---------------- sprites ----------------
def parse(text):
    out = []
    for m in re.finditer(r'\*([^*]+)\*|#([^#]+)#|_([^_]+)_|~([^~]+)~|\[([^\]]+)\]|([^*#_~\[]+)', text):
        g = m.groups()
        if g[0]: out.append((g[0], 'k'))
        elif g[1]: out.append((g[1], 'b'))
        elif g[2]: out.append((g[2], 'g'))
        elif g[3]: out.append((g[3], 'x'))
        elif g[4]: out.append((g[4], 'blank'))
        else: out.append((g[5], 'n'))
    return out
def shadow_box(w, h, r, fill, outline, ow):
    im = Image.new('RGBA', (w + 16, h + 18), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 12, w + 6, h + 12), r, fill=(0, 0, 0, 50))
    d.rounded_rectangle((3, 3, w + 3, h + 3), r, fill=fill, outline=outline, width=ow)
    return im, d
def rich_s(el, filled, state):
    sz = el['sz']; f = font(FA, sz); segs = parse(el['text'])
    ei = emoji(el['icon'], int(sz * 1.05)) if el.get('icon') else None
    def segw(t, s): return f.getlength(t) + (44 if s == 'blank' else 0)
    tw = sum(segw(t, s) for t, s in segs); ew = ei.width + 22 if ei else 0
    padx, pady = (40, 16) if el['box'] else (8, 6)
    w = int(tw + ew + 2 * padx); h = int(sz * 1.35 + 2 * pady)
    col = C['green'] if state == 'ok' else C['red'] if state == 'bad' else C[el['col']]
    if el['box']: im, d = shadow_box(w, h, min(40, h // 2), (255, 255, 255), col, 6)
    else: im = Image.new('RGBA', (w + 16, h + 18), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = 3 + padx; cy = 3 + h / 2
    if ei: im.paste(ei, (int(x), int(cy - ei.height / 2)), ei); x += ew
    base = C[el['col']] if not el['box'] and el['col'] in ('green', 'pink', 'blue', 'orange') else C['ink']
    for t, s in segs:
        if s == 'blank':
            bw = segw(t, s)
            if filled:
                d.rounded_rectangle((x + 4, cy - sz * 0.62, x + bw - 4, cy + sz * 0.62), 14, fill=(215, 250, 220))
                d.text((x + bw / 2, cy), t.strip(), font=f, fill=C['green'], anchor='mm')
            d.line((x + 8, cy + sz * 0.55, x + bw - 8, cy + sz * 0.55), fill=(120, 110, 160), width=5)
            x += bw; continue
        fill = base if s == 'n' else STY[s]
        d.text((x, cy), t, font=f, fill=fill, anchor='lm')
        if s == 'x':
            lw = f.getlength(t); d.line((x, cy + 2, x + lw, cy + 2), fill=C['red'], width=max(4, sz // 12))
        x += f.getlength(t)
    return rgba(im)
def ab_s(el, state):
    w, h = el['w'], 160; let, text = el['let'], el['text']
    col = C['green'] if state == 'ok' else C['red'] if state == 'bad' else C['purple']
    im, d = shadow_box(w, h, 50, (255, 255, 255) if state != 'bad' else (255, 238, 238), col, 8)
    d.ellipse((26, h / 2 - 54, 134, h / 2 + 54), fill=col); d.text((80, h / 2 + 3), let, font=font(FI, 64), fill='white', anchor='mm')
    sz = 62
    while font(FA, sz).getlength(text) > w - 300: sz -= 2
    d.text((170, h / 2 + 3), text, font=font(FA, sz), fill=C['ink'], anchor='lm')
    return rgba(im)
def pic_s(el):
    im = Image.open(IMG + el['name'] + '.png').convert('RGB'); s = el['h'] / im.height
    im = im.resize((int(im.width * s), int(el['h'])), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 80, 2))
    b = 14; w, h = im.width + 2 * b, im.height + 2 * b
    out = Image.new('RGBA', (w + 16, h + 18), (0, 0, 0, 0)); d = ImageDraw.Draw(out)
    d.rounded_rectangle((6, 12, w + 6, h + 12), 34, fill=(0, 0, 0, 60)); d.rounded_rectangle((3, 3, w + 3, h + 3), 34, fill='white')
    mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 24, fill=255)
    out.paste(im, (3 + b, 3 + b), mask); return rgba(out)
def pill(text, sz, bg, fg=(255, 255, 255), emo=None, path=FA, pad=(30, 12)):
    f = font(path, sz); tw = f.getlength(text); ei = emoji(emo, int(sz * 1.1)) if emo else None
    ew = ei.width + 16 if ei else 0
    w = int(tw + ew + 2 * pad[0]); h = int(sz * 1.3 + 2 * pad[1])
    im = Image.new('RGBA', (w + 12, h + 14), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 10, w + 6, h + 10), h // 2, fill=(0, 0, 0, 60))
    d.rounded_rectangle((3, 3, w + 3, h + 3), h // 2, fill=bg, outline=(255, 255, 255), width=4)
    x = 3 + pad[0]
    if ei: im.paste(ei, (int(x), int(3 + h / 2 - ei.height / 2)), ei); x += ew
    d.text((x, 3 + h / 2), text, font=f, fill=fg, anchor='lm'); return im
def chips_s(el):
    ps = [pill(t, el['sz'], C[el['col']]) for t in el['items']]; gap = 30
    w = sum(p.width for p in ps) + gap * (len(ps) - 1); h = max(p.height for p in ps)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); x = 0
    for p in ps: im.paste(p, (x, 0), p); x += p.width + gap
    return rgba(im)
def bubble_s(el):
    f = font(FA, 56); tw = f.getlength(el['text']); w = int(tw + 80); h = 104; t = 44
    fill = C[el['col']]
    im = Image.new('RGBA', (w + 16, h + t + 18), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, t + 12, w + 6, t + h + 12), 44, fill=(0, 0, 0, 50))
    d.rounded_rectangle((3, t + 3, w + 3, t + h + 3), 44, fill=fill, outline='white', width=5)
    tx = 70 if el['side'] == 'l' else w - 70
    d.polygon([(tx - 26, t + 8), (tx + 26, t + 8), (tx + (-10 if el['side'] == 'l' else 10), 2)], fill=fill)
    d.text((3 + w / 2, t + 3 + h / 2), el['text'], font=f, fill=C['ink'], anchor='mm'); return rgba(im)
def big_s(el):
    f = font(FA, el['sz']); tw = f.getlength(el['text'])
    im = Image.new('RGBA', (int(tw + 80), int(el['sz'] * 1.6)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((im.width / 2 + 6, im.height / 2 + 10), el['text'], font=f, fill=(0, 0, 0, 70), anchor='mm', stroke_width=12, stroke_fill=(0, 0, 0, 70))
    d.text((im.width / 2, im.height / 2), el['text'], font=f, fill=el['fill'], anchor='mm', stroke_width=12, stroke_fill=el['stroke'])
    return rgba(im)
def table_s(el, hl):
    # el: head=[col titles], rows=[[cell, ...], ...], widths=[px per column]; cells use the rich markup (*pink* #blue# _green_ ~strike~)
    widths = el['widths']; w = sum(widths); hh = 90; rh = el.get('rh', 130); h = hh + rh * len(el['rows'])
    im, d = shadow_box(w, h, 28, (255, 255, 255), C['purple'], 6); f = font(FA, el.get('sz', 46))
    d.rounded_rectangle((6, 6, w, hh + 3), 24, fill=(236, 228, 255))
    xs = [3]
    for cw in widths: xs.append(xs[-1] + cw)
    for j, t in enumerate(el['head']): d.text(((xs[j] + xs[j + 1]) / 2, 3 + hh / 2), t, font=font(FA, 46), fill=C['purple'], anchor='mm')
    for r, row in enumerate(el['rows']):
        y0 = 3 + hh + r * rh
        if hl == r: d.rectangle((9, y0 + 4, w - 3, y0 + rh - 4), fill=(255, 245, 190))
        d.line((3, y0, w + 3, y0), fill=(190, 180, 230), width=3)
        for j, cell in enumerate(row):
            lines = cell.split('|')
            for li, ln in enumerate(lines):
                segs = parse(ln); tw = sum(f.getlength(t) for t, _ in segs)
                x = (xs[j] + xs[j + 1]) / 2 - tw / 2; cy = y0 + rh / 2 + (li - (len(lines) - 1) / 2) * f.size * 1.3
                for t, st in segs:
                    fill = C['ink'] if st in ('n', 'blank') else STY[st]
                    d.text((x, cy), t, font=f, fill=fill, anchor='lm')
                    if st == 'x': d.line((x, cy + 2, x + f.getlength(t), cy + 2), fill=C['red'], width=5)
                    x += f.getlength(t)
    for x in xs[1:-1]: d.line((x, 3, x, 3 + h), fill=(190, 180, 230), width=3)
    return rgba(im)
def wordbox_s(el):
    f = font(FA, 58); gap = 70; tw = sum(f.getlength(x) for x in el['words']) + gap * (len(el['words']) - 1)
    w, h = int(tw + 120), 100
    im, d = shadow_box(w, h, 20, (255, 255, 255), C['purple'], 6); x = 3 + 60
    for t in el['words']: d.text((x, 3 + h / 2), t, font=f, fill=C['ink'], anchor='lm'); x += f.getlength(t) + gap
    return rgba(im)
def count_s(rem, frac):
    s = 190; im = Image.new('RGBA', (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((10, 16, s - 4, s - 2), fill=(0, 0, 0, 60)); d.ellipse((6, 6, s - 8, s - 8), fill=(255, 255, 255), outline=(230, 225, 245), width=14)
    d.arc((6, 6, s - 8, s - 8), -90, -90 + 360 * frac, fill=C['orange'], width=14)
    d.text((s / 2 - 1, s / 2 - 1), str(rem), font=font(FI, 86), fill=C['orange'], anchor='mm'); return rgba(im)
def stamp_s(kind): return rgba(emoji('✅' if kind == 'ok' else '❌', 100))
def strip_s(text):
    segs = parse(text); sz = 56; f = font(FA, sz); tw = sum(f.getlength(t) for t, _ in segs)
    while tw > 1640: sz -= 2; f = font(FA, sz); tw = sum(f.getlength(t) for t, _ in segs)
    w, h = int(tw + 80), int(sz * 1.35 + 28)
    im = Image.new('RGBA', (w + 16, h + 18), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 12, w + 6, h + 12), h // 2, fill=(0, 0, 0, 50))
    d.rounded_rectangle((3, 3, w + 3, h + 3), h // 2, fill=(40, 30, 90, 235)); x = 43
    for t, s in segs:
        d.text((x, 3 + h / 2), t, font=f, fill=(255, 215, 60) if s == 'k' else (255, 255, 255), anchor='lm'); x += f.getlength(t)
    return rgba(im)
def widget_s(kind):
    t = {'repeat': ('Your turn!', '🎤', C['pink']), 'think': ('Think!', '🤔', C['purple']), 'count': ('Think!', '🤔', C['orange'])}[kind]
    return rgba(pill(t[0], 54, t[2], emo=t[1], path=FA))

# ---------------- backgrounds ----------------
def grad(c1, c2):
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    g = (np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t)
    return np.broadcast_to(g, (H, W, 3)).astype(np.uint8).copy()
_bg = {}
def background(sc):
    key = sc['bgkey']
    if key in _bg: return _bg[key]
    if sc['kind'] in ('title', 'quizintro'):
        f = grad((120, 80, 220), (240, 110, 170)) if sc['kind'] == 'title' else grad((255, 150, 60), (240, 80, 120))
        im = Image.fromarray(f); d = ImageDraw.Draw(im, 'RGBA'); rng = np.random.default_rng(3)
        for _ in range(70):
            x, y, r = rng.integers(0, W), rng.integers(0, H), rng.integers(4, 16); d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 60))
    else:
        quiz = (sc['p'].get('head') or '').startswith('Quiz')
        f = grad((255, 240, 205), (255, 214, 170)) if quiz else grad((205, 232, 255), (175, 210, 250))
        im = Image.fromarray(f); d = ImageDraw.Draw(im, 'RGBA'); rng = np.random.default_rng(5)
        for _ in range(40):
            x, y, r = rng.integers(0, W), rng.integers(0, H), rng.integers(5, 14); d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 90))
        d.rounded_rectangle((96, 128, 1836, 892), 44, fill=(0, 0, 0, 35))
        d.rounded_rectangle((90, 118, 1830, 882), 44, fill=(255, 255, 255, 255), outline=(255, 255, 255), width=4)
        hp = pill(sc['p']['head'], 54, C['orange'] if quiz else C['purple'], emo=sc['p'].get('emo'))
        im.paste(hp, (110, 30), hp)
    _bg[key] = np.asarray(im.convert('RGB')).copy(); return _bg[key]

# ---------------- audio + timeline ----------------
ATEMPO = os.environ.get('ATEMPO', '1.15')
def load_audio(f):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f, '-af', f'atempo={ATEMPO}', '-ar', str(SR), '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()
def load_raw(f):  # clip audio: no speed change
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f, '-vn', '-ar', str(SR), '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()
def trim(a, th=0.012):
    env = np.convolve(np.abs(a), np.ones(441) / 441, 'same'); idx = np.where(env > th)[0]
    if len(idx) == 0: return a
    return a[max(0, idx[0] - 1500):min(len(a), idx[-1] + 3000)]
SCENES, LINES, PAUSES, CONF, SFX, CLIPSEG = [], [], [], [], [], []
def apply(sc, acts, t, dur=0.0, psecs=0.0):
    for a in acts:
        if a[0] == '@': apply(sc, [a[2:]], t + a[1], dur, psecs); continue
        op, args = a[0], a[1:]
        if op == 'confetti': CONF.append(t); SFX.append((t, 'chime')); continue
        for k in args:
            if op == 'pulse' and ':' in k:
                k, r = k.split(':'); sc['els'][k]['hl'].append((t, int(r))); continue
            el = sc['els'][k]
            if op == 'show':
                if el['t'] == 'count': el['win'].append((t, psecs)); continue
                if el['show'] is None or (el['hide'] is not None):
                    el['show'] = t; el['hide'] = None; SFX.append((t, 'pop'))
            elif op == 'hide': el['hide'] = t
            elif op == 'fill': el['fill'] = t; SFX.append((t, 'pop'))
            elif op in ('ok', 'bad'): el['state'] = (t, op); SFX.append((t, 'ding' if op == 'ok' else 'bonk'))
            elif op == 'pulse': el['pulses'].append(t)
def build():
    T = 0.5; voice = []
    for it in lesson.S:
        if it[0] == 'scene':
            kind, p = it[1], it[2]
            els = {}
            for i, e in enumerate(p['els']):
                e = dict(e); e.update(show=None, hide=None, fill=None, state=None, pulses=[], hl=[], win=[], idx=i)
                els[e['k']] = e
            sc = dict(kind=kind, p=p, t0=T, els=els, bgkey=(kind, p.get('head'), p.get('emo')), n=len(SCENES))
            k0 = 0
            for e in els.values():
                if not e['hid']: e['show'] = T + 0.15 + 0.1 * k0; k0 += 1
            SCENES.append(sc); SFX.append((T, 'swoosh')); T += 0.6
        elif it[0] == 'say':
            fa = AUD + it[1] + '.wav'
            a = trim(load_audio(fa)) if os.path.exists(fa) else np.zeros(int(SR * (0.8 + 0.38 * len(it[2].split()))), np.float32)
            d = len(a) / SR
            voice.append((T, a)); LINES.append((T, d, it[2], it[1])); apply(SCENES[-1], it[3], T, d)
            T += d + 0.45
        elif it[0] == 'clip':
            # ('clip', name, subs): full-screen story clip ROOT/clips/<name>.mkv with its own audio; subs=[(t0,t1,text),...]
            name, subs = it[1], it[2]; f = CLIPS + name + '.mkv'
            a = load_raw(f); d = len(a) / SR
            SCENES.append(dict(kind='clip', p={'head': ''}, t0=T, els={}, bgkey=('clip', name), n=len(SCENES), clip=f, subs=subs))
            voice.append((T, a)); SFX.append((T, 'swoosh')); T += d + 0.3
        elif it[0] == 'wait':
            T += it[1]
        else:
            kind, secs = it[1], it[2]
            PAUSES.append((T, secs, kind)); apply(SCENES[-1], it[3], T, psecs=secs)
            if kind == 'count':
                for j in range(int(secs)): SFX.append((T + j, 'tick'))
            T += secs + 0.35
    T += 1.2
    return T, voice
def tone(f0, f1, dur, amp, decay=8.0, kind='sin'):
    t = np.arange(int(dur * SR)) / SR; fr = np.linspace(f0, f1, len(t)); ph = 2 * np.pi * np.cumsum(fr) / SR
    w = np.sin(ph) if kind == 'sin' else np.sign(np.sin(ph)) * 0.5
    return (w * np.exp(-decay * t) * amp).astype(np.float32)
def sfx_bank():
    rng = np.random.default_rng(1)
    sw = rng.standard_normal(int(0.35 * SR)).astype(np.float32); sw = np.convolve(sw, np.ones(60) / 60, 'same')
    sw *= np.sin(np.linspace(0, np.pi, len(sw))) * 0.35
    ch = np.zeros(int(0.7 * SR), np.float32)
    for j, f in enumerate([1047, 1319, 1568, 2093]):
        s = tone(f, f, 0.4, 0.12, 7); o = int(j * 0.08 * SR); ch[o:o + len(s)] += s
    ding = tone(1319, 1319, 0.6, 0.18, 6) + tone(1760, 1760, 0.6, 0.12, 6)
    return {'pop': tone(500, 1100, 0.09, 0.2, 30), 'ding': ding, 'bonk': tone(240, 150, 0.25, 0.22, 10, 'sq'),
            'tick': tone(1800, 1800, 0.04, 0.12, 60), 'chime': ch, 'swoosh': sw}
def mix(path, total, voice):
    out = np.zeros(int(total * SR) + SR, np.float32)
    for t, a in voice: o = int(t * SR); out[o:o + len(a)] += a * 0.95
    bank = sfx_bank()
    for t, k in SFX:
        s = bank[k]; o = int(t * SR); out[o:o + len(s)] += s * 0.7
    pk = np.abs(out).max(); out = np.clip(out * min(1.0, 0.9 / max(pk, 1e-6)), -1, 1)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', path], input=out.tobytes(), check=True)

# ---------------- frame rendering ----------------
_sp = {}
def sprite(sc, el, filled, state, hl):
    key = (sc['n'], el['k'], filled, state, hl)
    if key not in _sp:
        t = el['t']
        if t == 'rich': s = rich_s(el, filled, state)
        elif t == 'ab': s = ab_s(el, state)
        elif t == 'pic': s = pic_s(el)
        elif t == 'emo': s = rgba(emoji(el['e'], el['size']))
        elif t == 'chips': s = chips_s(el)
        elif t == 'bubble': s = bubble_s(el)
        elif t == 'big': s = big_s(el)
        elif t == 'table': s = table_s(el, hl)
        elif t == 'wordbox': s = wordbox_s(el)
        _sp[key] = s
    return _sp[key]
_misc = {}
def misc(key, fn):
    if key not in _misc: _misc[key] = fn()
    return _misc[key]
def draw_el(frame, sc, el, T):
    if el['t'] == 'count':
        for t0, secs in el['win']:
            if t0 <= T < t0 + secs:
                rem = int(math.ceil(secs - (T - t0)) or 1); frac = 1 - (T - t0) / secs
                p = (T - t0) / 0.3; blend(frame, count_s(rem, frac), el['x'], el['y'], 0.6 + 0.4 * back(p), ease(p * 2))
        return
    if el['show'] is None or T < el['show']: return
    p = (T - el['show']) / 0.38; sc_ = 0.55 + 0.45 * back(p); al = ease(p * 1.6)
    if el['hide'] is not None and T >= el['hide']:
        q = (T - el['hide']) / 0.25
        if q >= 1: return
        al *= 1 - ease(q)
    for tp in el['pulses']:
        if 0 <= T - tp < 0.7: sc_ *= 1 + 0.09 * math.sin(math.pi * (T - tp) / 0.7)
    filled = el['fill'] is not None and T >= el['fill']
    if filled and T - el['fill'] < 0.45: sc_ *= 1 + 0.07 * math.sin(math.pi * (T - el['fill']) / 0.45)
    state = el['state'][1] if el['state'] and T >= el['state'][0] else None
    hl = None
    for t, r in el['hl']:
        if T >= t: hl = r
    if hl is not None:
        tl = max(t for t, r in el['hl'] if T >= t)
        if T - tl < 0.6: sc_ *= 1 + 0.035 * math.sin(math.pi * (T - tl) / 0.6)
    x, y = el['x'], el['y']
    s = sprite(sc, el, filled, state, hl)
    if el.get('left'): x = x + s.shape[1] / 2
    if el['t'] == 'emo': y += 7 * math.sin(2 * math.pi * (T * 0.55 + el['idx'] * 0.37))
    if el['t'] in ('big',): sc_ *= 1 + 0.015 * math.sin(2 * math.pi * T * 0.5)
    blend(frame, s, x, y, sc_, al)
    if state:
        q = (T - el['state'][0]) / 0.35; st = misc(('stamp', state), lambda: stamp_s(state))
        sx = x + s.shape[1] / 2 - 70 if el['t'] == 'ab' else x + s.shape[1] / 2 + 50
        blend(frame, st, sx, y, (0.3 + 0.7 * back(q)) * (1.6 - 0.6 * ease(q)), ease(q * 2) * al)
def scene_at(T):
    i = 0
    for j, sc in enumerate(SCENES):
        if sc['t0'] <= T: i = j
    return i
_cap = {}
def clip_frame(sc, T):
    # sequential reads inside one worker; seek only when the wanted frame is not the next one
    n = max(0, int(round((T - sc['t0']) * FPS))); f = sc['clip']
    cap, pos, last = _cap.get(f, (None, -1, None))
    if cap is None: cap = cv2.VideoCapture(f); pos = -1
    if n != pos + 1 and n != pos: cap.set(cv2.CAP_PROP_POS_FRAMES, n); pos = n - 1
    if n == pos + 1:
        ok, img = cap.read()
        if ok: last = cv2.cvtColor(cv2.resize(img, (W, H)), cv2.COLOR_BGR2RGB); pos = n
    _cap[f] = (cap, pos, last)
    return (last if last is not None else np.zeros((H, W, 3), np.uint8)).copy()
def render_scene(sc, T):
    if sc['kind'] == 'clip':
        frame = clip_frame(sc, T)
        for t0, t1, text in sc['subs']:
            if t0 <= T - sc['t0'] < t1:
                k = ('clipsub', text)
                if k not in _strip: _strip[k] = strip_s(text)
                blend(frame, _strip[k], W / 2, 990, 1.0, 1.0)
        return frame
    frame = background(sc).copy()
    for el in sc['els'].values(): draw_el(frame, sc, el, T)
    return frame
_strip = {}
def overlay(frame, T, sc):
    # subtitle strip: current line, kept through a following repeat pause
    cur = None
    for k, (t, d, text, i) in enumerate(LINES):
        end = t + d + 0.45
        for pt, ps, pk in PAUSES:
            if pk == 'repeat' and abs(pt - end) < 0.05: end = pt + ps
        if t - 0.1 <= T < end: cur = (t, text, i, end)
    if cur and sc['kind'] == 'board':
        t, text, i, end = cur
        if i not in _strip: _strip[i] = strip_s(text)
        a = ease((T - t + 0.1) / 0.2) * (1 - ease((T - end + 0.15) / 0.15))
        blend(frame, _strip[i], W / 2, 968, 1.0, a)
    for pt, ps, pk in PAUSES:
        if pt <= T < pt + ps:
            p = (T - pt) / 0.3; wdg = misc(('w', pk), lambda: widget_s(pk))
            wx = W - 110 - wdg.shape[1] / 2
            blend(frame, wdg, wx, 64, 0.6 + 0.4 * back(p), ease(p * 2))
            if pk != 'count':
                frac = 1 - (T - pt) / ps; bw = int((wdg.shape[1] - 50) * frac)
                x0 = int(wx - (wdg.shape[1] - 50) / 2)
                cv2.rectangle(frame, (x0, 112), (x0 + wdg.shape[1] - 50, 122), (255, 255, 255), -1)
                cv2.rectangle(frame, (x0, 112), (x0 + bw, 122), C['pink'] if pk == 'repeat' else C['purple'], -1)
    for t0 in CONF:
        if t0 <= T < t0 + 2.4: confetti(frame, T - t0, int(t0 * 100))
def confetti(frame, dt, seed):
    rng = np.random.default_rng(seed); n = 90
    xs = rng.uniform(0, W, n); vy = rng.uniform(380, 650, n); vx = rng.uniform(-80, 80, n); ph = rng.uniform(0, 6.28, n)
    cols = [C['pink'], C['blue'], C['green'], C['orange'], (255, 210, 30), C['purple']]
    for j in range(n):
        x = xs[j] + vx[j] * dt + 25 * math.sin(3 * dt + ph[j]); y = -30 + vy[j] * dt - rng.uniform(0, 300)
        w = int(8 + 7 * abs(math.sin(5 * dt + ph[j]))); h = 16
        if -20 < y < H: cv2.rectangle(frame, (int(x), int(y)), (int(x) + w, int(y) + h), cols[j % 6], -1)
def frame_at(T):
    i = scene_at(T); sc = SCENES[i]; f = render_scene(sc, T)
    if i > 0 and T - sc['t0'] < 0.3:
        g = render_scene(SCENES[i - 1], T); a = ease((T - sc['t0']) / 0.3)
        f = cv2.addWeighted(f, a, g, 1 - a, 0)
    overlay(f, T, sc)
    return f

def worker(args):
    k, f0, f1, out = args
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for n in range(f0, f1): p.stdin.write(frame_at(n / FPS).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == '__main__':
    total, voice = build()
    mode = sys.argv[1]
    if mode == 'info':
        print('total', round(total, 1), 'scenes', len(SCENES), 'lines', len(LINES))
        for sc in SCENES: print(round(sc['t0'], 1), sc['kind'], sc['p'].get('head'))
    elif mode == 'stills':
        os.makedirs(ROOT + 'stills', exist_ok=True)
        for t in sys.argv[2].split(','):
            cv2.imwrite(ROOT + f'stills/s_{float(t):07.1f}.jpg', cv2.cvtColor(frame_at(float(t)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    elif mode == 'video':
        out = sys.argv[2]; nf = int(total * FPS); nw = 4
        from multiprocessing import Pool
        parts = [(k, nf * k // nw, nf * (k + 1) // nw, ROOT + f'part{k}.mp4') for k in range(nw)]
        with Pool(nw) as pool: pool.map(worker, parts)
        open(ROOT + 'parts.txt', 'w').write(''.join(f"file '{p[3]}'\n" for p in parts))
        mix(ROOT + 'mix.wav', total, voice)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', ROOT + 'parts.txt', '-i', ROOT + 'mix.wav',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], check=True)
        print('done', out, round(total, 1))
