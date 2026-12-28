# 课堂笔记整理流程（bili-video-summary 四段式）

2026-12-20 试点：17-AIGC原理与传播实务 8 节理论课，每节一篇飞书文档 + 课程总目录，统一放在一个飞书文件夹。

## 1. 素材准备

- `fetch_transcripts.py`：调 `/vri-zelda/api/get-transcript` 抓平台字幕，免登录，输出 `transcripts/sXX.json`；`make_txt.py` 转成带起止秒的 `sXX.txt`（一行一句：起-止 文本）。
- `grab_frames.py 06 --sheet 240 360 7200`：用 ffmpeg 从 ppturl 纯 PPT 轨按等间隔抽帧，输出 `frames/sXX/tXXXXX.jpg` 与联络图 `sheet_*.jpg`；单帧补抓：`grab_frames.py 06 8100 8200`。
- 先看联络图选候选，再 Read 单帧全图确认字幕后写 caption；只选 PPT 页、示意图、授课回放、影片画面，不选签到二维码。

## 2. 每节结构（specs/sXX.json → build_note.py → drafts/sXX.xml → lark-cli docs +create）

1. `<title>`：`课程名｜第N节·第X周（YYYY-MM-DD）课堂笔记`（title 不写 seq）。
2. 来源段（学习通回放链接）＋两列表格（课程/本节/时长/说话内容来源/清晰度/整理状态）。
3. h1「视频概要」：一句话 + 总览表（序号、标题、摘要、起始时间码）。
4. 6–8 个内容 h1：标题不写“01/一、”，`seq="auto"` 自动编号；每节标题下开头放时间码段落，散文里自然带时间码；每节 1–3 张 `<img path="@./frames/sXX/tXXXXX.jpg" caption="HH:MM:SS 画面说明"/>`（caption 禁裸双引号）。
5. h1「收尾：可以直接拿走的三条」；最后一个内容分节不能叫“收尾：…”，可用“尾声：…”。
6. h1「字幕稿」：平台字幕，支持多段闭区间 `windows`，并可插说明段 `notes`；电影对白、外放媒体、无讲解放映段不逐字收，用说明段交代时间范围。
7. h1「校对说明」：列出按上下文改写的错词、不确定项与内容边界。

完整字段：`idx,title,info,oneliner,overview,sections,images,takeaways,transcript{windows,lead,notes},corrections,proofread`。

## 3. 字幕校对

- ASR 对人名、片名、术语同音错最多：越轴（月轴/阅轴/越州/越柔）、景别（井别/颈别）、教父（交付/脚婆/交互）、库里肖夫、藤井树、包纳萨拉、主光/辅光。
- `build_note.py` 用普通 `str.replace` 套 corrections，替换词必须写原文精确长串，避免误伤正常词；不要加不存在的占位词条。
- 教师口述的档期、平台介绍、剧情解读属于个人说法，写进校对说明“未另行核实”。

## 4. 写入飞书与核验

```powershell
$cli = "...\lark-cli.exe"
cd _work\notes
& $cli docs +create --as user --doc-format xml --content '@./drafts/s06.xml' --parent-token <folder_token> --format json > create_s06.json
& $cli docs +fetch --as user --doc <doc_id> --scope outline --max-depth 2 --format json > outline_s06.json
py -3 verify_outline.py s06
```

- 看 `new_blocks` 里 `block_type=image` 的数量是否等于 spec 里图片数；outline 里 h1 应为「视频概要」+ 各分节 +「收尾」+「字幕稿」+「校对说明」；`warnings` 为空。
- 顶部导航：`docs +update --command block_insert_after --block-id 0 --doc-format xml --content '<p>导航：<a href="...">返回课程总目录</a>｜上一节…｜下一节…</p>'`，插在 title 之后、来源段之前。
- 总目录单独一篇 `catalog.xml`，8 行表格列出节次、时间、主题、截图数与笔记链接，放进同一个文件夹。

## 5. 已知坑

- 第 2 节（2026-09-20）平台字幕只有外放视频声、没有教师语音，抽测与云主机 whisper 均证实；正文改按 PPT 画面与文档截图整理，并在信息表与校对说明写明证据限制。
- 平台 AI 视频简介不可当事实引用，最多作线索。
- 放映占比高的课（s01、s06、s07、s08）用 transcript windows 切掉纯放映段，正文用“课堂放映”小节保留画面节点与时间范围。
- 图片数在 info 表、list 长度、create 返回的 image blocks 三处要一致；曾出现 s02/s06 info 手写 11 与实选 12/16 不一致。

## 6. 推广规范（2026-12-20 05 课程第 1 节教训）

### 文件夹结构

- 学期根文件夹 `学习通课程记录（2026-2027学年第1学期）` 下，一门课一个课堂笔记文件夹，统一命名 `课序号-课程名｜课堂笔记（N 节）`，与其它课程的课堂笔记文件夹平级；不要把新课程文件夹建进已有课程文件夹内部。
- 每个课程文件夹内部只放：该课程总目录 1 篇 + 该课程各节笔记文档；不要混入其他课程或空文件夹。
- 单节笔记顶部固定放返回该课程总目录的导航链接。

### 图片规格（每节 1–3 张）

- 每节正文至少 1 张图；优先取 PPT 知识页、例题页、演算页。
- 若 `ppturl` 轨长期停在标题页、没有可用的知识页（05 第 1 节即如此），从同节课的 `teacher_url` 教师讲台机位或 `video_url` 教室机位截取黑板板书、投影文字、课堂现场作为课堂参考图；caption 写明 `HH:MM:SS 教师讲台机位：黑板写有…`，并在校对说明“内容边界”写明图片来自教师机位、正文依据平台字幕整理。
- 同一张静止标题页不要反复出现在多个分节；不同分节选不同时间点的不同黑板板书或画面。
- 联络图只用于选帧，不直接进文档；选中的单帧要 Read 放大确认 caption。

### 写入后核验（硬闸门）

- `docs +create` 后看 `warnings` 为空、`new_blocks` 中 `block_type=image` 数等于 spec 图片数。
- 必须回读**全文**（`docs +fetch --detail with-ids`）核对：`<h1>` 数符合预期（概要+分节+收尾+字幕稿+校对说明）、`<img>` 数等于 spec 图片数、正文字符数与本地 `drafts/sXX.xml` 同一量级、顶部导航存在。只看 outline 不足以发现正文被截断。
- 已出现事故：05 第 1 节初次写入后只剩前两节与 0 张图（单节正文 6547 字符），outline 却能列出全部标题；后按本地完整 `drafts/s01.xml` 执行 `docs +update --command overwrite` 重建，补教师机位 7 张 + 原 PPT 2 张共 9 张图，重插顶部导航后回读全文为 12 个 `<h1>`、9 张 `<img>`、约 4 万字符。
- 文档编辑/重建后必须重新交付并说明核验数据，不能只报 outline 正常。

## 7. 2026-12-28 增补：viewful-study 轻量融合与异常回放

### 7.1 viewful-study 轻量融合层（不推翻原 8 节规范）

- 视频概要表后加「本节速览」4 条分节导航（01–02、03–04、05–06、07–08），方便先扫结构。
- 8 节正文与 8 张配图保持原样，图注补齐来源：`教师机位 / 学生机位 / 课件画面 + 学习通智播课堂回放`。
- 8 节之后加 h1「一图看懂：本节知识脉络」＋ 图前结论句群＋ `<html5-block path="@./viewful/sXX/widget.html"/>`。widget 为自包含 HTML/CSS（不依赖外网字体或脚本），内容为按时间排序的 8 张要点卡 + oneliner + 来源脚注。
- 文末「参考来源」5 条：回放页、上一节课堂笔记、课程总目录、学习通课程列表、GitHub 私有库。
- 校验：`lark-cli docs +script --command parse --content '@./drafts/sXX.xml' --format json` 应 `ok=true / assessment.status=passed`；`docs +create` 的 `new_blocks` 应出现 8 个 `image` + 1 个 `html5-block`；全文回读 `<html5-block ... data-ref="html5_1">` 计 1 个。
- 实测记录：2026-12-28 六篇常规笔记全部创建成功，回读均为 15 个 h1、8 张图、1 个 html5-block；飞书端渲染观感需实际打开文档确认，再决定是否回填前面的课时。

### 7.2 异常回放：不编造 8 节课堂笔记

- 触发条件：平台字幕 `get-transcript` 重试仍为空，且教师轨/课件轨抽样空白或黑屏、学生机位抽样为空教室、音轨平均约 -67dB 这类近静音；先记录证据再定性质，不能直接推断停课。
- 处理：建「回放异常说明」文档（标题带 `（回放异常说明）`），保留核查结论、核查记录表、空教室截图证据、一图看懂体检卡 `html5-block`、后续处理建议、整理说明；参考来源同上。
- 目录行状态与常规区分：主题「回放异常说明（空教室、无字幕）」、状态「异常登记：待确认停课/补录」，不计入常规 8 节笔记数量，manifest 用 regular_notes/anomaly_notes 分开记。

### 7.3 素材缺失时的回退链与口径

- 平台字幕残缺（如 473 条仅 6252 字）：本地 faster-whisper `large-v3-turbo` 转写（RTX 5070 Ti，模型缓存 `_work/models/faster-whisper`），并入平台尾部条目； PPT 轨 OCR 作关键词佐证；最终只写中性课堂要点稿，不引用讲话原文，spec 设 `transcript.omit=true`，正文只留「转写说明」，不附机器转写原稿。
- 平台字幕极稀疏（240 条/1842 字）且课件黑屏、教师机位拍空讲台、学生机位有效：本地 ASR 试跑出现重复幻觉时弃用，改写「稀疏字幕课堂纪要」，每节 3 段，正文明确标注缺失与不确定项（AI 依赖、展板尺寸/文本、提交时间等）。
- 平台字幕 0 条且音轨近静音：按 PPT 轨等间隔采样做 OCR（如 50 帧得 35 条/11484 字），正文以「课件要点（非课堂口述）」口径呈现，不假装是教师逐字讲稿。

### 7.4 发布脚本与同步

- `scripts/publish_increment_notes.py` 支持同轮发布多门课、同课连续两节（s11 常规 + s12 异常）以及 `regular|anomaly` 两种状态文案；发布后必须回读全文、总目录行数与上一节「下一节」链接。
