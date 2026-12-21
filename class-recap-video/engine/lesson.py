# DEMO lesson spec: shows every element type and item kind. Copy this file, then replace the content.
# Items:  scene(kind, head=, emo=, els=[...])   kind: 'title' | 'quizintro' | 'board'   (head 'Quiz...' = orange quiz board)
#         say(id, text, *actions)               one TTS line; id must be unique; screen markup below is stripped for TTS
#         pause(kind, secs, *actions)           'repeat' (🎤 Your turn!), 'think' (🤔), 'count' (countdown; show a CD element)
#         clip(name, subs)                      full-screen ROOT/clips/<name>.mkv with its own audio; subs=[(t0,t1,text)]
#         wait(secs)                            silence
# Screen markup: *x* pink key word, #x# blue, _x_ green answer, ~x~ red crossed-out (never SPEAK a wrong form), [x] blank filled by ('fill',k)
# Actions: ('show',k..) ('hide',k..) ('fill',k) ('ok',k) ('bad',k) ('pulse',k) ('pulse','table:row') ('confetti',) ('@',delay,<action>)
# Elements with hid=False are on screen when the scene opens; hid=True ones wait for a 'show'.
# Layout: 1920x1080; board scenes have a white card from (90,118) to (1830,882); subtitle strip sits at y=968; widget top right.
S = []
ASR_PROMPT = "A friendly teacher talks to children: Kira has six erasers. Jenny has only three erasers. Yes, she does."
def scene(kind, **p): S.append(('scene', kind, p))
def say(i, t, *a): S.append(('say', i, t, list(a)))
def pause(kind, secs, *a): S.append(('pause', kind, secs, list(a)))
def clip(name, subs): S.append(('clip', name, subs))
def wait(secs): S.append(('wait', secs))
def rep(text):  # repeat-pause length from sentence length
    n = len(text.replace('*', '').split()); return round(1.5 + 0.4 * n, 1)
def m(i, t, *a):  # model sentence + repeat pause
    say(i, t, *a); pause('repeat', rep(t))
# element helpers
def R(k, text, x, y, sz=70, hid=True, box=True, col='purple', icon=None, left=False):
    return dict(k=k, t='rich', text=text, x=x, y=y, sz=sz, hid=hid, box=box, col=col, icon=icon, left=left)
def E(k, e, x, y, size=150, hid=True): return dict(k=k, t='emo', e=e, x=x, y=y, size=size, hid=hid)
def P(k, name, x, y, h=380, hid=True): return dict(k=k, t='pic', name=name, x=x, y=y, h=h, hid=hid)   # ROOT/img/<name>.png
def AB(k, let, text, x, y, hid=True, w=1250): return dict(k=k, t='ab', let=let, text=text, x=x, y=y, hid=hid, w=w)
def CH(k, items, x, y, col='blue', hid=True, sz=60): return dict(k=k, t='chips', items=items, x=x, y=y, col=col, hid=hid, sz=sz)
def B(k, text, x, y, side='l', hid=True, col='cyan'): return dict(k=k, t='bubble', text=text, x=x, y=y, side=side, hid=hid, col=col)
def BIG(k, text, x, y, sz=130, hid=False, fill=(255, 214, 40), stroke=(110, 40, 150)):
    return dict(k=k, t='big', text=text, x=x, y=y, sz=sz, hid=hid, fill=fill, stroke=stroke)
def TAB(k, x, y, head, rows, widths, hid=True, sz=46, rh=130):
    return dict(k=k, t='table', x=x, y=y, head=head, rows=rows, widths=widths, hid=hid, sz=sz, rh=rh)
def BOX(k, words, x, y, hid=True): return dict(k=k, t='wordbox', words=words, x=x, y=y, hid=hid)
def CD(k, x=1700, y=230): return dict(k=k, t='count', x=x, y=y, hid=True)

# ---- 1 Hello (title)
scene('title', els=[BIG('t1', 'Magic School', 960, 300, 140), R('t2', 'Kira and Jenny', 960, 450, 60, hid=False, col='pink'),
                    P('k', 'kira', 960, 740, 340, hid=False)])
say('a01', "Hello, boys and girls!", ('confetti',))
say('a02', "Today, let's learn together. Are you ready?", ('pulse', 't1'))
# ---- 2 Story clip from the courseware video
clip('demo_clip', [(0.0, 2.8, "One day at Magic School…"), (2.8, 7.4, "Class, I have one pen.")])
# ---- 3 Teach a model sentence, then ask
scene('board', head='How many?', emo='🧮', els=[
    P('k', 'kira', 520, 400, 420, hid=False), R('q', 'How many erasers does Kira have?', 1250, 260, 56),
    R('a', 'She *has* [six] erasers.', 1250, 450, 70), B('b', 'More, more, more!', 1250, 640, 'l')])
say('b01', "Look at Kira. How many erasers does Kira have?", ('show', 'q'))
pause('think', 2.5)
m('b02', "She *has* six erasers.", ('show', 'a'), ('@', 0.8, 'fill', 'a'))
say('b03', "Kira says: More, more, more!", ('show', 'b'))
# ---- 4 Table + right/wrong
scene('board', head='have or has?', emo='💡', els=[
    TAB('tb', 960, 360, ['Who', 'Verb'], [['I / you / we / they', '*have*'], ['#he# / #she# / #it#', '*has*']], [800, 500]),
    R('w1', 'She _has_ ten pens.', 960, 700, 58, icon='✅'), R('w2', 'She ~have~ ten pens.', 960, 810, 58, icon='❌')])
say('c01', "I, you, we, they: have.", ('show', 'tb'), ('@', 0.3, 'pulse', 'tb:0'))
say('c02', "He, she, it: has.", ('pulse', 'tb:1'), ('show', 'w1'), ('@', 1.5, 'show', 'w2'))
# ---- 5 Little teacher A/B with countdown
scene('board', head='Little teacher', emo='🎓', els=[AB('A', 'A', 'He has two rulers.', 960, 330),
                                                   AB('B', 'B', 'He have two rulers.', 960, 560), CD('cd')])
say('d01', "You are the little teacher! Which one is right? A or B?", ('show', 'A'), ('@', 1.0, 'show', 'B'))
pause('count', 4, ('show', 'cd'))
say('d02', "A is right! He has two rulers.", ('ok', 'A'), ('@', 1.0, 'bad', 'B'), ('confetti',))
# ---- 6 Hook for next lesson + goodbye
scene('title', els=[BIG('t1', 'Next time...', 960, 330, 150), E('e', '🪄', 960, 650, 220, hid=False)])
say('e01', "Kira is very proud. But what happens next? See you next time. Bye-bye!", ('confetti',))
