# lesson.py -> ROOT/lines.json (the TTS input) and ROOT/script.md (the human-readable script delivered with the video).
# Markup (*x* #x# _x_ ~x~ [x]) is stripped from the spoken text. Usage: ROOT=/path python3 make_lines.py "Video title"
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
D = os.environ.get('ROOT', os.path.dirname(HERE)).rstrip('/') + '/'
import lesson
def plain(t): return re.sub(r'\s+', ' ', re.sub(r'[*#_~\[\]]', '', t)).strip()
lines, seen = [], set()
for it in lesson.S:
    if it[0] == 'say':
        assert it[1] not in seen, 'duplicate id ' + it[1]; seen.add(it[1])
        lines.append({'id': it[1], 'text': plain(it[2])})
json.dump(lines, open(D + 'lines.json', 'w'), ensure_ascii=False, indent=1)
words = sum(len(x['text'].split()) for x in lines)
md = [f"# {sys.argv[1] if len(sys.argv) > 1 else 'Video script'}", "",
      "🎤 = child repeats, 🤔 = thinking pause, ⏱ = answer countdown, 🎬 = story clip", ""]
for it in lesson.S:
    if it[0] == 'scene':
        md += ["", f"## {it[2].get('head') or it[1]}", ""]
    elif it[0] == 'say': md.append(f"- {plain(it[2])}")
    elif it[0] == 'pause':
        icon = {'repeat': '🎤 repeat', 'think': '🤔 think', 'count': '⏱ countdown'}[it[1]]
        md.append(f"  - ({icon} {it[2]} s)")
    elif it[0] == 'clip':
        md += ["", "## 🎬 Story clip", ""] + [f"- {t}" for _, _, t in it[2]]
open(D + 'script.md', 'w').write('\n'.join(md) + '\n')
print(len(lines), 'lines,', words, 'words  (budget ~650-740 words for 10-11 min incl. pauses)')
