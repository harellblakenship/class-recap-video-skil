# Transcribe every take with faster-whisper, count word errors against the script, copy the best take to ROOT/aud/best/.
# Best = fewest word errors, then shortest (longer takes usually contain an ad-lib or a repeat).
# Usage: ROOT=/path/to/project python3 asr.py [id1,id2,...]     (results accumulate in ROOT/asr.json)
# Lines printed with <<< still have errors: rewrite the line or make more takes (tts.py with more takes), then re-run for those ids.
import json, re, difflib, subprocess, sys, os, shutil
import numpy as np
from faster_whisper import WhisperModel
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
D = os.environ.get('ROOT', os.path.dirname(HERE)).rstrip('/') + '/'
L = {x['id']: x['text'] for x in json.load(open(D + 'lines.json'))}
try:
    import lesson; PROMPT = getattr(lesson, 'ASR_PROMPT', '')
except Exception: PROMPT = ''
m = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=4)
NUM = {'1':'one','2':'two','3':'three','4':'four','5':'five','6':'six','7':'seven','8':'eight','9':'nine','10':'ten'}
def toks(t):
    t = re.sub(r'[*#_~\[\]]', '', t).lower().replace('’', "'").replace('-', ' ')
    t = re.sub(r'\b(10|[1-9])\b', lambda x: NUM[x.group(1)], t)
    return re.findall(r"[a-z']+", t)
def load(f):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f, '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()
res = json.load(open(D + 'asr.json')) if os.path.exists(D + 'asr.json') else {}
ids = sys.argv[1].split(',') if len(sys.argv) > 1 else list(L)
os.makedirs(D + 'aud/best', exist_ok=True); bad = []
for i in ids:
    r = {}
    for t in sorted(d for d in os.listdir(D + 'aud') if d.startswith('take')):
        f = f'{D}aud/{t}/{i}.wav'
        if not os.path.exists(f): continue
        a = load(f); a2 = np.concatenate([np.zeros(8000, np.float32), a, np.zeros(8000, np.float32)])
        segs, _ = m.transcribe(a2, language='en', initial_prompt=PROMPT or None, beam_size=5, condition_on_previous_text=False)
        hyp = ' '.join(s.text for s in segs).strip()
        rt, ht = toks(L[i]), toks(hyp); sm = difflib.SequenceMatcher(a=rt, b=ht, autojunk=False)
        err = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != 'equal')
        r[t] = {'hyp': hyp, 'err': err, 'dur': round(len(a) / 16000, 2)}
    if not r: print(i, 'NO TAKES'); continue
    best = min(r, key=lambda t: (r[t]['err'], r[t]['dur']))
    r['best'] = best; res[i] = r
    shutil.copy(f'{D}aud/{best}/{i}.wav', f'{D}aud/best/{i}.wav')
    if r[best]['err']: bad.append(i)
    print(i, best, [(t, r[t]['err'], r[t]['dur']) for t in r if t != 'best'], '|', r[best]['hyp'], '  <<<' if r[best]['err'] else '', flush=True)
    json.dump(res, open(D + 'asr.json', 'w'), indent=1)
print('STILL WRONG:', ','.join(bad) if bad else 'none')
