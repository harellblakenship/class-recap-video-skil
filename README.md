# Class Recap Video Skill / 课件补学视频 Skill

## 中文简介

这是一个给 AI agent（Claude Code 等）用的 Skill：根据英语课件（pptx）、课本截图或板书照片，为一年级小朋友制作约 10 分钟的**全英文互动教学视频**，给没来上课的孩子补课。流程包括解析课件、写脚本、小米 MiMo TTS 配音、语音识别逐句核对、动画渲染、成片核对和交付。

## English Overview

A Skill for AI agents that turns English courseware (pptx), textbook screenshots or whiteboard photos into ~10-minute, all-English, interactive teaching videos for Grade 1 children who missed class: courseware mining, script writing, Xiaomi MiMo TTS voice-over, ASR take selection, animated rendering, final per-line audio check and delivery.

## 功能亮点 / Features

- 先示范、再停下来让孩子跟读（Your turn! 🎤），讲故事时提问并留思考时间（Think! 🤔）
- 挖出课件里点击才出现的文字和隐藏页，剪入课件自带的故事动画片段
- "Little teacher" A/B 选择题 + 倒计时 + 打勾打叉 + 彩纸音效
- 每句配音做 3 个 take，用 faster-whisper 转写，自动挑错词最少、最短的那个
- 成片按句子时间窗逐句核对，避免整片转写时 whisper 漏句造成的假报错
- 1920x1080 / 25fps，4 进程并行渲染，11 分钟视频约 4–6 分钟渲染完

## 结构 / Layout

```
class-recap-video/
  SKILL.md            完整标准程序（给 agent 读）
  engine/
    setup.sh          装依赖、下载字体（每个新容器跑一次）
    pptx_extract.py   课件 -> 每页文字 / 点击顺序 / 隐藏页 / 媒体清单
    lesson.py         视频规格示例（唯一需要改写的文件）
    make_lines.py     lesson.py -> lines.json（配音稿）+ script.md（脚本）
    tts.py            小米 MiMo TTS（mimo-v2.5-tts, Chloe）
    asr.py            转写每个 take，挑最好的
    render.py         渲染 info / stills / video
    fullcheck.py      成片逐句核对
```

## 快速开始 / Quick start

```bash
P=/home/user/lesson; mkdir -p $P && cp -r class-recap-video/engine $P/
bash $P/engine/setup.sh $P
python3 -I $P/engine/pptx_extract.py lesson.pptx $P 15-52     # 读 $P/ppt_outline.md，然后改写 engine/lesson.py
cd $P && python3 engine/make_lines.py "Title" && python3 engine/tts.py lines.json aud Chloe 3 && python3 engine/asr.py
python3 engine/render.py stills 5,60,300 && python3 engine/render.py video out.mp4
python3 engine/fullcheck.py out.mp4
```

示例 `lesson.py` 用到 `img/kira.png` 和 `clips/demo_clip.mkv`，它们来自课件，不放在仓库里：换成你自己课件里的图片和片段即可（做法见 SKILL.md 4.3）。

需要：Python 3、ffmpeg、NotoColorEmoji 和 Inter 字体、小米 MiMo TTS 的访问权限（`MIMO_API_KEY`，在 claude.ai 云容器里由代理注入）。
