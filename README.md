# chaoxing-scraping

学习通（超星）「智播课堂」课程回放记录抓取与归档的私人经验库：接口笔记、在已登录浏览器里直接跑的抓取脚本、导出与飞书归档用的脚本。

第一次整理于 2026-12-20（2026-2027 学年第 1 学期：12 门课、180 条上课记录、141 条已发布回放、74 条视频简介）；2026-12-23 增补「增量重抓」流程并实测（已发布回放 141 → 147，新增 6 条，另有 1 条直播中）；2026-12-28 再次增量实测（已发布回放 147 → 154，新增 7 条：6 条未开始→已发布、1 条直播中→已发布；5 条有平台字幕、2 条字幕接口返回空数组，未开始 25 条、无回放 1 条）。只用来整理本人账号里本人的课程记录，不绕过登录，也不抓取他人的数据。

## 目录

| 路径 | 内容 |
| --- | --- |
| `docs/chaoxing-zhinbo-api.md` | 智播课堂的页面与接口笔记：周列表、上课记录、回放页字幕、状态码（含 `1=直播中`）和踩过的坑、增量核对方法 |
| `docs/workflow.md` | 一次完整归档的操作顺序：登录 → 抓取 → 增量核对 → 飞书归档 → 回读校验 |
| `docs/class-notes-workflow.md` | 课堂笔记（四段式）整理与飞书归档规范 |
| `docs/video-streams-and-transcript.md` | 三路 m3u8、远程截帧、平台字幕与时长采集 |
| `scripts/chaoxing_fetch.js` | 在已登录页面的 DevTools Console / 浏览器 evaluate 里运行的抓取函数（含 `readPageParams`） |
| `scripts/collect_increment.py` | 对比旧快照与重抓周列表，找新增已发布/直播中课节，抓新增回放字幕与时长，输出增量 JSON/CSV |
| `scripts/fetch_course.py` | 从课程详情抓全课字幕与时长（课堂笔记素材） |
| `scripts/normalize_export.py` | 把课程详情 JSON 规整成 CSV / JSON |
| `scripts/build_feishu_xml.py` | 生成飞书文档 XML 草稿（每课一篇 + 总目录） |
| `config.example.json` | 参数示例；真实学号、加密串、cookie 不要提交（见 `.gitignore`） |

## 最短路径

1. 在浏览器里登录智播课堂「我的课程」：`https://fanyalubodata.fanya.chaoxing.com/starcloud/list?type=2&ut=s&s=<...>&space_token=<...>`（入口地址从学习通首页的「智播课堂」点进去后复制地址栏）。
2. 在列表页打开 DevTools Console，整段粘贴 `scripts/chaoxing_fetch.js`。
3. `await chaoxing.fetchWeeks({...})` 抓第 1–20 周的周列表（用 `chaoxing.saveJson` 存成 `data/raw/list_all_weeks.json`），按 `courseinfoid` 去重得到课程清单；对每门课 `await chaoxing.fetchCourseRecords({...})` 拿完整「上课记录」，存到 `data/course_detail/`（每门课一个 `{course, arry}` 结构的 JSON）。
4. 运行：

   ```bash
   python scripts/normalize_export.py data/course_detail -o out/学习通上课记录.csv --json out/学习通上课记录.json --list-json data/raw/list_all_weeks.json --order order.json --clones clones.json
   python scripts/build_feishu_xml.py courses out/学习通上课记录.json --out-dir out/xml --fetch-date 2026-12-20 --semester-tag 2026-2027-1
   ```

5. 按 `docs/workflow.md` 的飞书归档步骤用 lark-cli 建文档，把课程文档链接写进 `links.json` 后生成并创建总目录。

## 增量重抓（学期中段定期做）

1. 在已登录列表页执行 `chaoxing.readPageParams()` 拿到当前参数，重新 `fetchWeeks` 第 1–20 周，另存为 `data/raw/increment_<日期>/weeks_1_20.json`（不要覆盖旧基线）。
2. 只为「含新增已发布回放」的课程重抓 `getclassrecord` 详情，存到同目录 `course_detail/`。
3. 运行：

   ```bash
   python scripts/collect_increment.py \
     --baseline data/学习通上课记录_2026-2027-1.json \
     --weeks data/raw/increment_2026-12-23/weeks_1_20.json \
     --course-detail-dir data/raw/increment_2026-12-23/course_detail \
     --out-dir data/raw/increment_2026-12-23 \
     --fetched 2026-12-23
   ```

   输出 `increment_summary.json`、`new_published.csv`、`transcripts/`。切换状态：`0 -> 3` 新增已发布回放，`1 -> 3` 直播结束转已发布回放，`0 -> 1` 直播中；匹配键用「课程名 + 日期 + 节次」，避免克隆课程 ID 变化误判。详细步骤见 `docs/workflow.md` 第 3.5 节。

## 注意

- `data/`、`raw/`、cookie、学号、`loginname` / `loginnameenc` 一律不进仓库（见 `.gitignore`）。
- 回放链接带 `speechid` 和 `enc`，需要登录本人学习通账号才能打开，不能当公开链接分享。
- 平台接口可能随版本调整；文档记的是 2026-12 实测可用的路径和参数。每学期复用前先用一门课试抓、和页面上看到的条数对一遍。
- 增量脚本默认 `status=3` 才算已发布回放；`status=1` 直播中只列出，不进已发布计数，等它变为 3 后再跑一次会归入新增。
