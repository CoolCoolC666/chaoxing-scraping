# 一次完整归档的操作顺序

以 2026-2027 学年第 1 学期（2026-12-20 抓取）为例。每学期复用只需要换学年、学期和输出目录。

## 0. 登录并打开智播课堂

- 桌面浏览器登录学习通，从首页点进「智播课堂」，地址形如 `https://fanyalubodata.fanya.chaoxing.com/starcloud/list?type=2&ut=s&s=<...>&space_token=<...>`。
- 如果让自动化浏览器代抓：新开标签打开上面的入口 URL → 会跳到 passport2 登录页 → 请本人接管扫码 / 验证码 → 回到列表页后再在页面里执行脚本。
- 不要试图去读本机浏览器的 cookie 数据库（Edge 运行时被锁）。

## 1. 拿请求参数

- 在列表页打开 DevTools → Network，筛 `getmodellist-data`，随便点一个请求看 Form Data：`loginname`、`loginnameenc`、`fid`、`xn`、`xq`、`role`、`type`。
- 把真实值放进 `config.local.json`（已在 `.gitignore` 里，不要提交）。

## 2. 抓周列表（找课程清单）

在列表页 Console 粘贴 `scripts/chaoxing_fetch.js`，然后：

```js
const weeks = await chaoxing.fetchWeeks({ xn: 2026, xq: 1, fid: 18638, loginname, loginnameenc });
// weeks[i] = { week, count, list }
const courses = {};
for (const w of weeks) for (const r of w.list) if (!courses[r.courseinfoid]) courses[r.courseinfoid] = r;
console.table(Object.values(courses).map(c => ({ id: c.courseinfoid, name: c.name, jsgh: c.jsgh, kcbh: c.kcbh, enc: c.courseinfoenc })));
```

- 周列表顺手存一份：`chaoxing.saveJson('list_all_weeks.json', weeks)`，放进 `data/raw/`；导出时 `--list-json` 用它补全开课学院、课程性质。
- 按 `courseinfoid` 去重，记下每门课的 `courseinfoid`、`courseinfoenc`、`jsgh`（`empcode`）、`kcbh`。
- 注意同名的克隆课程（见接口笔记第 8 节），后面会合并。

## 3. 抓每门课的上课记录并落盘

```js
const arry = await chaoxing.fetchCourseRecords({ xn: 2026, xq: 1, fid: 18638, jsgh: '13023', kcbh: '20190005', enc: '<courseinfoenc>', id: 1302242 });
chaoxing.saveJson('1302242_军事理论.json', { course: { courseinfoid: 1302242, enc: '<courseinfoenc>', name: '军事理论', teacher: '夏文来', jsgh: '13023', kcbh: '20190005' }, arry });
```

- 文件统一放到 `data/course_detail/`，命名 `<courseinfoid>_<课程名>.json`，结构固定为 `{ course, arry }`，`normalize_export.py` 直接吃这个结构。
- 每门抓完确认 `arry.length === pageInfo.totalResult`（脚本里 `fetchCourseRecords` 会自动 `console.warn`）。

## 4.（可选）语音字幕

- 需要另开 `psp-zelda.chaoxing.com` 的回放页（`pcplayerurl`），在回放页 Console 里调用 `chaoxing.fetchTranscript({ speechid, enc: speechenc })`。
- 本次只实测了接口，未纳入归档。

## 5. 规整导出

```bash
python scripts/normalize_export.py data/course_detail \
  -o out/学习通上课记录.csv --json out/学习通上课记录.json \
  --list-json data/raw/list_all_weeks.json \
  --order order.json --clones clones.json \
  --semester "2026-2027学年第1学期" --semester-tag 2026-2027-1 --fetched 2026-12-20
```

- `order.json`：课程名 → 两位序号（如 `{"军事理论": "04"}`），序号可沿用本地课程文件夹的编号；不传就按 courseinfoid 顺序排。
- `clones.json`：克隆课程映射（如 `{"军事理论": 1302235}`），用于在课程文档和总目录里加「重复课程」备注；没有就传不传都行。
- 输出的 CSV 列：课程序号、课程、教师、课程编号、周次、日期、星期、节次、教室、状态、视频简介、回放链接。

## 6. 飞书归档

结构（2026-2027-1 采用）：

```
云空间 / 28-新学期（folder）
└── 学习通课程记录（2026-2027学年第1学期）（folder）
    ├── 00-总目录｜学习通上课记录（2026-2027-1）
    ├── 04-军事理论｜学习通上课记录（2026-2027-1）
    ├── 05-网络与新媒体研究方法｜学习通上课记录（2026-2027-1）
    └── …
```

每门课文档：课程信息 4 列表（教师 / 课程编号 / 开课学院 / 课程性质 / 课节记录 / 视频简介）+ 「课节一览」7 列表（周次、日期、节次、教室、状态、回放、视频简介）+ 备注（非常规上课日、克隆课程）。

```bash
# 1) 生成每门课的 XML 草稿
python scripts/build_feishu_xml.py courses out/学习通上课记录.json --out-dir out/xml --fetch-date 2026-12-20 --semester-tag 2026-2027-1
# 2) 逐篇创建（--content 用 @相对路径；--parent-token 是归档子文件夹 token）
lark-cli docs +create --doc-format xml --content "@04_军事理论.xml" --parent-token <folder_token>
# 3) 把每篇返回的 url 写进 links.json：{"军事理论": "https://.../docx/xxx", ...}
# 4) 生成总目录并创建
python scripts/build_feishu_xml.py toc out/学习通上课记录.json --out-file out/xml/00_总目录.xml --links links.json --fetch-date 2026-12-20 --semester-tag 2026-2027-1
lark-cli docs +create --doc-format xml --content "@00_总目录.xml" --parent-token <folder_token>
```

XML 写法上踩过的点：

- 整篇 `<title>…</title>` 只能有一个；正文标题从 `<h1>` 起，不要跳级（用 `seq="auto"` 会自动编号，我们用纯文本，未编号）。
- 表格：`<table><colgroup><col width="58"/>…</colgroup><thead><tr><th background-color="light-gray">…`；正文单元格用 `vertical-align="top"`；列宽加起来约 820。
- 状态列上色：已发布 `light-green`、未开始 `light-gray`、无回放 `light-orange`；其他格子不上色。
- 链接写 `<a href="…">观看回放</a>`；回放链接里的 `&` 必须写成 `&amp;`。
- 单元格里换行写 `<br/>`；文本里的 `&`、`<`、`>` 都要转义；引号不用转。
- `lark-cli docs +create` 返回里通常只有 `document_id` / `revision_id` / `url`，不要等 `warnings` 字段。

## 7. 回读校验（必做）

```bash
lark-cli docs +fetch --doc <document_id> --doc-format xml --format json
```

按每门课检查：

- `<title>` 与预期标题一致；
- 日期单元格里的 `<br/>周X` 个数 == `课节记录` 条数；
- `观看回放` 链接数 == 已发布回放数；`psp-zelda.chaoxing.com/vri-zelda/index?speechid=` 出现次数相同；
- `暂无（平台未生成）` 次数 == 已发布但无简介数 + 无回放数。

总目录检查：课程链接的 href 与 12 篇课程文档 URL 顺序一致、周历 18 行、总数（180 / 141 / 38 / 1 / 74）对得上。

另外用 `--detail full` 回读可确认底色和列宽生效（simple 详情会省略这些样式）。

## 8. 留痕

- 任务目录写 `README.md`：归档位置、文档清单（标题 + 链接 + 计数）、本地文件、口径、待办。
- 原始接口返回（周列表、课程详情）留在 `_work` 或 `data`，不进仓库。
- 未开始的课节（本次 38 条，第 15–18 周）要等开课后重抓；重抓后是覆盖还是追加，先想清楚再动飞书文档。
