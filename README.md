# chaoxing-scraping

学习通（超星）「智播课堂」课程回放记录抓取与归档的私人经验库：接口笔记、在已登录浏览器里直接跑的抓取脚本、导出与飞书归档用的脚本。

第一次整理于 2026-12-20（2026-2027 学年第 1 学期：12 门课、180 条上课记录、141 条已发布回放、74 条视频简介）。只用来整理本人账号里本人的课程记录，不绕过登录，也不抓取他人的数据。

## 目录

| 路径 | 内容 |
| --- | --- |
| `docs/chaoxing-zhinbo-api.md` | 智播课堂的页面与接口笔记：周列表、上课记录、回放页字幕，字段、状态码和踩过的坑 |
| `docs/workflow.md` | 一次完整归档的操作顺序：登录 → 抓取 → 规整 → 飞书归档 → 回读校验 |
| `scripts/chaoxing_fetch.js` | 在已登录页面的 DevTools Console / 浏览器 evaluate 里运行的抓取函数 |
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

## 注意

- `data/`、`raw/`、cookie、学号、`loginname` / `loginnameenc` 一律不进仓库（见 `.gitignore`）。
- 回放链接带 `speechid` 和 `enc`，需要登录本人学习通账号才能打开，不能当公开链接分享。
- 平台接口可能随版本调整；文档记的是 2026-12 实测可用的路径和参数。每学期复用前先用一门课试抓、和页面上看到的条数对一遍。