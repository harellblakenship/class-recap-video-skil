---
name: class-recap-video
description: 根据英语课件（pptx）、课本截图或板书照片，为一年级小朋友制作约10分钟的全英文补学/复习/复述教学视频：写脚本、小米 MiMo 配音、自动核对、动画渲染、交付。
---

# 课件 → 一年级英语补学视频：标准程序

这个 Skill 记录一位一年级英语老师已经验收过的做法（教材单元例：G1 Unit 2 School Life）。照着做，能直接做出他认可的视频；不要回到被否掉的老路（幻灯片 + 字幕、夹中文、两分钟速览）。

## 0. 先认清是哪种视频

| 类型 | 输入 |
|---|---|
| 补学视频（最常见） | 当天课件 pptx + "上到第几页、哪几页是预习" |
| 复述视频 | 板书/故事地图照片 + 课文原图：按故事地图分段，每段先跟读句子，再看图自己复述 |
| 语法复习视频 | 课本截图（语法表 + 练习题）：讲规则 → 跟读 → Little teacher → Quiz |

如果工作区里有以前做过的同类视频（各自的 `engine/`、`lines.json`、`*脚本.md`），先打开最近那个抄结构。

## 1. 硬性要求（老师定的，不能改）

- **观众**：没来上课的一年级小朋友。视频要**教**，不是把知识点"飘过去"。
- **全英文、简单英语、不出现中文**（画面和配音都不要）。
- **时长约 10 分钟**（10–12 分钟都可以接受）。
- **每个句型**：先示范 → 停下来让孩子跟读（画面出现 "Your turn! 🎤" 和进度条）。
- **讲故事时**一路问简单的英文问题，留思考时间（"Think! 🤔"），再给答案。
- **动画要足**：元素逐个弹出、强调、打勾打叉、彩纸、课件里的故事动画片段。不是"一页幻灯片 + 一行字幕"。
- **挖课件的点击动画和隐藏元素**：点击才出现的文字、问题、答案都要放进视频。
- **结尾留下节课的钩子**（"What happens next? See you next time!"）。钩子要来自后面几页课件；如果是自己编的，交付时说明。
- 课件里标为隐藏的页（`show="0"`）默认跳过，交付时说一句。

## 2. 输入在哪里

- 课件：老师上传的 pptx（每天一份，可能很大，几百 MB 也正常），或者老师电脑上的课件文件夹（需要时再申请访问）。工作区里已经有就直接用，不用去连老师的电脑。
- 老师会说"今天上到第 N 页""1–14 页是预习"。预习页做成 1–1.5 分钟快速复习，正课页完整讲。没说范围就按整份课件，并在交付时说明。
- 老师发的图片（板书、课本截图）用能读图的工具直接看。

## 3. 工具包

通用模板：和本文件放在一起的 `engine/` 文件夹（已用一段 71 秒小样跑通：配音 → 选 take → 渲染 → 全片核对）。

| 文件 | 作用 |
|---|---|
| `setup.sh` | 每次新容器都要跑：装 faster-whisper、opencv，下载 Andika / Patrick Hand 字体 |
| `pptx_extract.py` | 解压课件，输出每页文字 + 点击顺序 + 隐藏页 + 备注 + 用到的图片/视频 → `ppt_outline.md` |
| `lesson.py` | **视频规格（唯一要写的文件）**：场景、台词、停顿、动作。模板是一个覆盖所有元素的示例 |
| `make_lines.py` | lesson.py → `lines.json`（配音稿）+ `script.md`（脚本），并报告总词数 |
| `tts.py` | 小米 MiMo TTS，每句单独一次调用，每句做 3 个 take |
| `asr.py` | whisper 转写每个 take，和脚本逐词对比，挑最好的放进 `aud/best/` |
| `render.py` | 渲染：`info` / `stills t1,t2` / `video out.mp4`（4 进程并行 + 混音 + 音效） |
| `fullcheck.py` | 成片按每句的时间窗切开再转写，逐句核对混音后的成片 |

工作目录放在容器本地盘（如 `/home/user/<名字>/`，引擎复制到它的 `engine/` 下），**不要在网络盘/共享盘上渲染**（慢）。所有脚本靠环境变量 `ROOT` 或"engine 的上一级目录"找项目目录。

```bash
P=/home/user/1222; mkdir -p $P && cp -r <本 Skill 文件夹>/engine $P/
bash $P/engine/setup.sh $P
python3 -I $P/engine/pptx_extract.py "<课件>.pptx" $P 15-52
```

## 4. 步骤

### 4.1 读课件（别只看文字）

1. 读 `ppt_outline.md`：每页文字、`[click N]` 顺序、隐藏页、备注、媒体文件。
2. 看图：用 Read 打开 `x/ppt/media/` 里的关键图片（故事插图、人物 png）。需要整页缩略图时：`soffice --headless --convert-to pdf` 再 `pdftoppm -r 40 -png -f A -l B`（大课件很慢，只转需要的页）。
3. 故事动画在 `x/ppt/media/media*.mp4`（1920x1080，自带英文原声，画面区域裁剪 `crop=1440:810:240:135` 可去掉黑边/字幕区）。先用 whisper 转写拿到每句时间，再决定剪哪几段。
4. 按讲课顺序列出：故事情节、目标句型、新词、课堂游戏/练习、下节课的内容（做钩子）。

### 4.2 写 lesson.py

先读模板 `lesson.py` 顶部注释（元素、标记、动作语法），再写。典型结构（约 10 分钟）：

1. 开场（20 秒）：Hello → 今天学什么 → "Are you ready? Let's go!"
2. （有预习页时）快速复习 1–1.5 分钟，可用一段故事动画（`clip`）。
3. 正课按课件顺序分 4–6 段。每段：看图/看片段 → 提问 + `think` 停顿 → 给答案 → 句型示范 + `repeat` 停顿（用 `m()`）。
4. 课堂游戏改成 "Little teacher"（A/B 选项 + `count` 倒计时 + 打勾打叉）或填空。
5. 小结 "Let's remember"（把句型放一起再读一遍）。
6. 钩子 + "See you next time. Bye-bye!"

**写稿规则（配音能不能用，基本在这一步决定）：**

- 只用简单短句，一句一个意思。**一行 `say` = 一次 TTS 调用**，一行不超过约 20 个词。
- **词数预算**：Chloe 约 0.7 秒/词（风格提示里写 "natural pace" 也不会变快），渲染时 `atempo=1.15` 提速。10–11 分钟总共约 **650–740 词**（不含停顿）。`make_lines.py` 会报告词数。
- 停顿长度：跟读 `rep(text)` = 1.5 + 0.4×词数 秒；思考 2–2.5 秒；倒计时 4 秒。
- **不要写** "Say: ..."、"Ha ha!"、中文、表情、拟声词：Chloe 会念乱。跟读提示用 "Your turn!" 或直接示范。
- **永远不要念错误形式**（"haves"、"likes" 跟在 does 后面）：TTS 会把它念成正确形式。错误形式只在画面上用 `~haves~`（红色划掉），口播说 "After does, we say like, not likes" 这种只含正确词的句子要先确认 ASR 能对上；对不上就改成只在画面展示。
- 单个词的台词（数数 "one, two..."）TTS 偶尔会重复（"nine, nine"）：`render.py` 的 `trim()` 会截首尾静音；仍重复时把这一句挪到更长的句子里，或者截取第一个有声段。
- 名字（Kira、Ben、Miss Sue）放进 `lesson.ASR_PROMPT`，ASR 才认得出来。

### 4.3 素材

- 插图：从 `x/ppt/media/` 挑图，裁剪/去透明后存为 `img/<名字>.png`，用 `P('k', '<名字>', x, y, h)` 显示。
- 故事片段：
  ```bash
  ffmpeg -ss T0 -i x/ppt/media/media1.mp4 -t DUR -vf crop=1440:810:240:135,scale=1920:1080,fps=25 \
    -c:v libx264 -preset veryfast -crf 16 -c:a pcm_s16le -ar 44100 -ac 1 clips/<名字>.mkv
  ```
  然后在 lesson.py 里写 `clip('<名字>', [(t0, t1, '字幕'), ...])`。字幕要和原声逐字一致（先用 whisper 转写原声）。
- 一段片段 5–20 秒最好，整段动画放完会太长（复述视频放完整版就到 13 分 51 秒）。
- 需要镜头推拉（Ken Burns）在课件大图上指点人物、数东西时，在 render.py 里加一种 stage 场景：整张课件大图做背景，按时间插值相机中心和缩放，再叠加数字徽章、红圈、问号遮罩等元素。

### 4.4 配音（小米 MiMo TTS，Chloe）

- 接口：`POST https://api.xiaomimimo.com/v1/chat/completions`，OpenAI 风格。`model: mimo-v2.5-tts`，`audio: {format: wav, voice: Chloe}`，user 消息放风格提示，**assistant 消息放要念的文字**。返回 `choices[0].message.audio.data`（base64 wav）。
- 凭证：设置环境变量 `MIMO_API_KEY`。在已配置代理、会自动注入凭证的云容器里（比如 claude.ai 云环境），随便写一个假值即可，不用向老师要 key。需要老师提供 key 时，提醒用完去小米后台换掉。
- 风格提示必须写 "Read the text exactly as written, word for word, once. Do not add, repeat, skip or change any words"（`tts.py` 已内置）。Chloe 英语好，但会偶尔重复句子、加词、说中文就乱。
- 命令：
  ```bash
  cd $P && python3 engine/make_lines.py "视频标题" && python3 engine/tts.py lines.json aud Chloe 3
  python3 engine/asr.py          # 每句挑"错词最少、其次最短"的 take
  ```
- `asr.py` 最后打印 `STILL WRONG: ...`。对这些句子：先看 `asr.json` 里的转写，确认是真念错还是 ASR 听错（名字最常被听错）。真错就改写句子（换个说法）或多做几个 take（`tts.py lines.json aud Chloe 6 id1,id2` 补 take4–6），再 `asr.py id1,id2`。**全部 0 错才能进渲染。**

### 4.5 渲染

```bash
cd $P && python3 engine/render.py info                     # 总时长、场景表，先核对时长在 10–12 分钟
python3 engine/render.py stills 5,40,120,300,480           # 抽帧，用 Read 打开检查
python3 engine/render.py video out.mp4                     # 11 分钟大约 4–6 分钟渲染
```

抽帧检查：文字有没有出白卡/被挡、有没有豆腐块（□）、图片是否变形、字幕条和元素是否重叠、倒计时/打勾是否在对的位置。每个场景至少看一帧。改 lesson.py 后只重渲染 stills，满意了再出整片（整片只渲染一次）。

### 4.6 成片核对

```bash
ROOT=$P python3 engine/fullcheck.py out.mp4
```

它按每句的时间窗切开成片音频再转写，报告混音后丢句、截断、错位的句子。**不要只整片转写一次**：whisper 遇到长停顿/倒计时会悄悄跳过整句，造成假报错。报出来的名字（Kira→"Hiro"）和片段原声通常是 ASR 的错，先听再改。

## 5. 画面风格（已验收的样子）

- 1920x1080、25fps。字体 Andika Bold（儿童易读），表情用 NotoColorEmoji，数字/字母徽章用 Inter Black。
- 场景类型：`title`（紫粉渐变 + 大标题）、`board`（浅蓝底 + 白卡 + 左上角标题胶囊）、`Quiz` 开头的 board 自动变橙色、`quizintro`、`clip`（全屏故事片段 + 底部字幕条）。
- 颜色约定：粉色 = 关键词（`*x*`），蓝色 = he/she/it（`#x#`），绿色 = 答案（`_x_`），红色划线 = 错误形式（`~x~`），`[x]` = 先空着、之后填入。
- 当前句子显示在底部深色字幕条（关键词黄色），跟读停顿期间保留。
- 每个元素出现都有弹出动画和 pop 音效；对 = ding + ✅，错 = bonk + ❌，表扬 = 彩纸 + chime；倒计时有 tick。

## 6. 交付

1. 成片和脚本复制到共享的项目文件夹里按日期命名的子文件夹，比如 `1222-recap/12.22补学视频.mp4` 和 `12.22补学视频脚本.md`（`script.md` 改名即可）。引擎代码和 `lines.json` 也复制一份到同一文件夹的 `engine/`，以后改起来方便。复制后约 10 秒再 `ls -la` 确认大小（网络盘）。
2. 回复里附上 mp4 和脚本（`attached_outputs`），用中文写，先说结果：时长、覆盖第几到第几页、钩子是什么（自编的要说明）、跳过了哪些隐藏页、配音已逐句核对。
3. 老师要存到自己电脑时，再申请那个文件夹的权限；电脑或硬盘不在线就告诉老师文件在项目文件夹里。

## 7. 附带交付：家长群文字回顾（老师要时才做）

- 中文写，英文目标句保留英文；**纯文本，不用 Markdown**；用 emoji 点缀（老师说"字符画"时指的是 emoji，不是 ASCII 字符画）。
- 结尾原文照录老师给的作业清单，一字不改。
- 存成 `.txt` 放当天文件夹，方便他直接复制到微信。

## 8. 踩坑清单

- 容器每天会丢 `/tmp` 和 pip 安装：每次先跑 `setup.sh`，课件重新解压。
- GitHub raw 被墙；字体从 fonts.gstatic.com 拿。用旧版 IE 的 User-Agent 请求 Google Fonts CSS，会拿到一个完整的 .woff；用现代 UA 会拿到按语种拆分的子集，第一个是西里尔字母，渲染出来全是豆腐块。Andika 没有 "→"，画面上别用箭头字符。
- 场景里的元素坐标以 1920x1080 为准；白卡区域约 (90,118)–(1830,882)，底部 y≈968 是字幕条，右上角是 "Your turn!"/"Think!" 挂件，别把元素放在那里。
- 每段跟读停顿太短孩子来不及：用 `rep()`，别手写短停顿。
- 视频超长时先删旁白（每少 10 个词约少 6 秒），别砍跟读/思考停顿。
- 渲染出的 `part*.mp4`、`mix.wav`、`aud/take*` 都是临时文件，不要复制进项目文件。
