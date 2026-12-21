# Final check on the FINISHED MP4: cut the mixed soundtrack at every line's own time window (timeline rebuilt by render.build())
# and transcribe each window, so a missing, cut-off, misplaced or garbled line is caught after mixing.
# (Transcribing the whole file in one go is NOT reliable: whisper silently skips sentences after long pauses/countdowns.)
# Usage: ROOT=/path python3 fullcheck.py out.mp4   -> prints lines with word errors; writes ROOT/fullcheck.txt
import subprocess, numpy as np, re, difflib, sys, os
from faster_whisper import WhisperModel
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
D = os.environ.get('ROOT', os.path.dirname(HERE)).rstrip('/') + '/'
import render, lesson
render.build()
m = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=4)
raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', sys.argv[1], '-vn', '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
A = np.frombuffer(raw, np.float32).copy()
NUM = {'1':'one','2':'two','3':'three','4':'four','5':'five','6':'six','7':'seven','8':'eight','9':'nine','10':'ten'}
def toks(t):
    t = re.sub(r'[*#_~\[\]]', '', t).lower().replace('’', "'").replace('-', ' ')
    return re.findall(r"[a-z']+", re.sub(r'\b(10|[1-9])\b', lambda x: NUM[x.group(1)], t))
checks = [(t, d, text, i) for t, d, text, i in render.LINES]
for sc in render.SCENES:
    if sc['kind'] == 'clip': checks += [(sc['t0'] + a, b - a, txt, 'clip') for a, b, txt in sc['subs']]
checks.sort(); out = []; bad = 0; total = 0
prompt = getattr(lesson, 'ASR_PROMPT', None) or None
for t, d, text, i in checks:
    a = A[int(max(0, t - 0.15) * 16000):int((t + d + 0.25) * 16000)]
    a = np.concatenate([np.zeros(8000, np.float32), a, np.zeros(8000, np.float32)])
    hyp = ' '.join(s.text for s in m.transcribe(a, language='en', initial_prompt=prompt, beam_size=5, condition_on_previous_text=False)[0]).strip()
    r, h = toks(text), toks(hyp); sm = difflib.SequenceMatcher(a=r, b=h, autojunk=False)
    err = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != 'equal'); total += len(r)
    line = f"[{t:7.1f}] {i:6} err={err}  {re.sub(r'[*#_~]', '', text)}  ||  {hyp}"
    out.append(line)
    if err: bad += err; print(line, flush=True)
open(D + 'fullcheck.txt', 'w').write('\n'.join(out))
print(f'{len(checks)} lines checked, {bad} word errors in {total} words. Clip lines and names (Kira -> "Hiro") are often ASR mistakes: listen before fixing.')
