# Voice every line with Xiaomi MiMo TTS, N takes per line (one API call per sentence per take).
# Usage: python3 tts.py ROOT/lines.json ROOT/aud Chloe 3 [only_ids_comma]
# Writes ROOT/aud/take1/<id>.wav ... takeN/<id>.wav; existing files are skipped, so re-running only fills gaps.
# Credential: in the claude.ai cloud container the proxy injects it for api.xiaomimimo.com, so any dummy key works.
import json, os, sys, base64, urllib.request, time
from concurrent.futures import ThreadPoolExecutor
lines = json.load(open(sys.argv[1], encoding="utf-8"))
out, voice, takes = sys.argv[2], sys.argv[3], int(sys.argv[4])
only = set(sys.argv[5].split(",")) if len(sys.argv) > 5 and sys.argv[5] else None
key = os.environ.get("MIMO_API_KEY", "dummy-key-proxy-injects")
STYLE = os.environ.get("TTS_STYLE", (
    "Read the text exactly as written, word for word, once. Do not add, repeat, skip or change any words, "
    "and do not add sounds like 'ah', 'oh' or 'eh'. Voice: a warm, cheerful English teacher talking to six-year-old "
    "children, speaking clearly and a little slowly, with friendly energy."))
def job(args):
    s, k = args
    d = os.path.join(out, f"take{k}"); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, s["id"] + ".wav")
    if os.path.exists(f) and os.path.getsize(f) > 1000: return f"skip {k} {s['id']}"
    body = {"model": "mimo-v2.5-tts",
            "messages": [{"role": "user", "content": STYLE}, {"role": "assistant", "content": s["text"]}],
            "audio": {"format": "wav", "voice": voice}}
    err = ""
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://api.xiaomimimo.com/v1/chat/completions", data=json.dumps(body).encode(),
                  method="POST", headers={"Content-Type": "application/json", "api-key": key})
            r = json.load(urllib.request.urlopen(req, timeout=120))
            open(f, "wb").write(base64.b64decode(r["choices"][0]["message"]["audio"]["data"]))
            return f"ok {k} {s['id']}"
        except Exception as e:
            err = repr(e)[:300]
            try: err += " " + e.read().decode()[:300]
            except Exception: pass
            time.sleep(3 * (attempt + 1))
    return f"err {k} {s['id']} {err}"
jobs = [(s, k) for k in range(1, takes + 1) for s in lines if not only or s["id"] in only]
with ThreadPoolExecutor(int(os.environ.get("TTS_THREADS", "6"))) as ex:
    res = list(ex.map(job, jobs))
errs = [r for r in res if r.startswith("err")]
print(f"done: {len(res)} jobs, {len(errs)} errors"); print("\n".join(errs))
