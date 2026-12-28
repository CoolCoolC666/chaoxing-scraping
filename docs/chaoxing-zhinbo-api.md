# 学习通智播课堂接口笔记

> 实测时间：2026-12-20；增量核对：2026-12-23、2026-12-28。平台：学习通「智播课堂」（fanyalubodata.fanya.chaoxing.com / psp-zelda.chaoxing.com）。
> 参数里的学校代码、学年学期、学号等以当时页面请求为准；下面写「本次」的值只是示例。

## 1. 入口与登录

- 「我的课程」列表页：`https://fanyalubodata.fanya.chaoxing.com/starcloud/list?type=2&ut=s&s=<token>&space_token=<token>`
  - `s`、`space_token` 是学习通首页跳转时带的一次性参数，过期后重新从首页点「智播课堂」进入即可。
- 未登录时会跳到 `https://passport2.chaoxing.com/login?loginType=4&newversion=true&refer=...`。
  登录（扫码 / 验证码，需本人操作）后回到上面列表页，之后页面内的同源 `fetch` 自带登录态。
- 拿到登录态的两种办法：
  1. 本人在桌面浏览器登录，在列表页开 DevTools Console 粘贴 `scripts/chaoxing_fetch.js`（最省事）。
  2. 用内置浏览器 / 自动化浏览器打开入口 URL，请本人接管完成登录，再在页面上下文里 `evaluate` 执行抓取代码。
- 本机 Edge 的 cookie 库（`Network/Cookies`）在浏览器运行时被独占锁定，不要去读它；直接用已登录页面的会话即可。

## 2. 周列表：列出一周内的课节

`POST https://fanyalubodata.fanya.chaoxing.com/starcloud/getmodellist-data`
`Content-Type: application/x-www-form-urlencoded`

| 参数 | 本次的值 / 说明 |
| --- | --- |
| `fid` | 学校代码，本次 `18638` |
| `page` | 页码，从 1 开始 |
| `pagesize` | 传空字符串（服务端按 10 条分页） |
| `xn` | 学年，`2026` 表示 2026-2027 学年 |
| `xq` | 学期，`1` |
| `type` | `2`（智播课堂当周课程） |
| `ut` | `s` |
| `djz` | 周次，`1`–`20`（本次抓到 18 周有课节，19–20 周为空） |
| `role` | `3`（学生） |
| `mycoursetype` | `0` |
| `loginname` | 学号；从已登录页面发出的任意一次该请求的 Form Data 里复制，不要写进仓库 |
| `loginnameenc` | 与 `loginname` 对应的加密串，同上 |

返回：`data.list[]` 每条是一节课（已排课的课节，不是整门课），关键字段：

- 课节：`id`、`skrq`（上课日期 `YYYY-MM-DD`）、`djz`（周次）、`jc`（节次 `1-2`）、`skdd`（教室）、`status`、`strlzbstatus`
- 回放：`speechid`、`speechenc`、`pcplayerurl`、`mobileplayerurl`、`videourl`（教师画面 m3u8）
- 课程：`courseinfoid`、`courseinfoenc`、`name`、`kcbh`、`jsxm`（教师）、`jsgh`（教师工号）、`empcode`、`departmentname`、`jxbmc`（教学班）、`kclb`（课程类别）、`kcxz`（课程性质）、`kccc`
- 分页：`data.pageInfo{ totalPage, totalResult, pagesize, currentPageNo, beginResult }`

## 3. 课程详情页

`GET https://fanyalubodata.fanya.chaoxing.com/starcloud/getcoursehead?id=<courseinfoid>&ut=s&ischange=true&enc=<courseinfoenc>`

- 返回的是一个 Vue 页面，页面的 args 里带课程 model；页面主体是「上课记录」列表，对应下面的接口。
- 抓数据不必解析这个页面，直接用第 4 节的接口。

## 4. 上课记录：一门课的全部课节（含未开始）

`POST https://fanyalubodata.fanya.chaoxing.com/starcloud/getclassrecord`
`Content-Type: application/x-www-form-urlencoded`

| 参数 | 本次的值 / 说明 |
| --- | --- |
| `djz` | 空字符串 |
| `page` | 页码，从 1 开始（每页 10 条） |
| `status` | 空字符串 |
| `xn` / `xq` / `fid` | 同上 |
| `jsgh` | 教师工号（周列表里的 `jsgh` / `empcode`） |
| `kcbh` | 课程编号（周列表里的 `kcbh`） |
| `enc` | `courseinfoenc`（周列表里的 `courseinfoenc`） |
| `id` | `courseinfoid` |

返回：`data.arry[]`，每条一节，关键字段：

- 课节：`id`、`skrq`、`djz`、`jc`、`skdd`、`status`、`strlzbstatus`、`schedule_status`
- 回放：`speechid`、`speechenc`、`pcplayerurl`、`mobileplayerurl`、`videourl`、`teacherurl`、`studenturl`、`ppturl`（后三路是教师 / 学生 / PPT 三画面的 m3u8）
- 简介：`introduction`（平台给这节课生成的 AI 摘要，可能为空字符串）
- 其他：`lessonid` / `lessonsid`、`is_ai_analysis`、`create_type_text`、`department`、`jsxm`、`jsgh`、`kcbh`、`courseinfoenc`、`classroom_share_url`
- 分页：`data.pageInfo`

要点：

- 取「一门课的全部课节」用这个接口翻页，不要靠周列表；周列表只能看到当周，而且第 15 周起可能挂在别的课程 ID 下（见第 8 节）。
- `arry` 的顺序不保证按日期（补录课节会排在末尾），展示与导出前按 `skrq` + 节次起始数字排序。

## 5. 回放页

- PC：`https://psp-zelda.chaoxing.com/vri-zelda/index?speechid=<speechid>&enc=<speechenc>`（即 `pcplayerurl`）
- 移动端：`/vri-zelda/mobilemain?speechid=<>&enc=<>`
- 页面结构：左侧教师 / 学生 / PPT 三画面视频；右侧标签「课节 / 语音字幕 / 教学分析 / 知识点词云」；下方「视频 / 笔记」。打开同样需要登录态。

## 6. 回放页相关接口（实测到的）

| 接口 | 说明 |
| --- | --- |
| `GET https://psp-zelda.chaoxing.com/vri-zelda/api/get-transcript?speechid=<>&enc=<>&type=` | 语音字幕。返回 JSON 数组 `[{speaker, start, end, text}, ...]`。本次抽查 军事理论、马克思主义基本原理、数字文化传播(选修)、AIGC原理与传播实务、大学英语Ⅳ 均有数据，约 65–100 KB/节。2026-12-23 在本机 Windows 用 Python `urllib` 直连也成功取到 6 节新增回放的字幕；在浏览器里跨域调用仍需在 `psp-zelda.chaoxing.com` 页面上下文里执行。 |
| `GET https://fanyalubodata.fanya.chaoxing.com/starcloud/api/get-long-summary?speechid=<>&enc=<speechenc>&lessonid=<lessonid>` | 返回 `{summary:{code,msg,summary}}`。实测内容是偏课程级的泛泛介绍，参考价值有限，没有整批调用。 |
| `get-summary`、`keywords`、`get-ppt` 等 | 回放页网络请求里见到过，未细测。 |

## 7. 状态码与字段特征

| `status` | `strlzbstatus` | 含义 | 字段特征 |
| --- | --- | --- | --- |
| `3` | 正常（查看回放） | 已发布，可看回放 | `speechid`、`pcplayerurl` 有值；`introduction` 可能有视频简介 |
| `1` | 直播中 | 正在上课，尚未发布回放 | 有 `speechid`、`pcplayerurl`（指向 live 地址）；不计入已发布回放，后续可能转为 `3` |
| `0` | 未开始 | 已排课、还没上课 | `id` 为 `"0"`、`speechid` 为空、无 `pcplayerurl` |
| `-1` | 无回放 | 已到上课日期但平台没录播 | 无 `speechid`、无回放链接 |

## 8. 踩过的坑

1. **克隆课程（最重要）**：本次 4 门课在平台里各有两个 `courseinfoid`——军事理论 1302242 / 1302235、公共关系学 1312906 / 1312904、马克思主义基本原理 1312875 / 1312874、大学英语Ⅳ 1318781 / 1318772。周列表从第 15 周起换成了新 ID，但旧 ID 的 `getclassrecord` 里也有第 15–17 周的未来排课。逐个比对后：两边的 `(skrq, jc)` 集合一致，`speechid` / `speechenc` 与 `introduction` 完全相同。处理办法：按课程名合并成一篇，并在笔记里写明。
   核对代码的思路：`set((skrq, jc))` 相等 + 逐条 `speechid` 相等 → 合并。
2. **`introduction` 可为空、且可能整门课为空**：本次 12 门课里 4 门一条简介都没有；已发布的课节也可能个别没有。导出时区分「未开始（无简介正常）」与「已发布但平台未生成」。
3. **原始数组顺序不可靠**：补录课节（如周五第 10-11 节）排在数组末尾，展示或合并前按日期排。
4. **调课 / 补录课节**：本次出现过周日（2026-09-20）、周六（2026-10-10）、周五（2026-11-13）、第 18 周排到周一 / 周二的课节；按日期排、并单独列一条「非常规上课日」备注，不要默认都是同一星期几。
5. **完整性校验**：第 1–18 周周列表合计 180 条 = 12 门课详情合计 180 条；每门课 `arry.length == pageInfo.totalResult`。每学期抓完对一遍总数。
6. **未开始的条目没有 `speechid`**：访问回放 / 字幕前先判断 `status === 3`。
7. **入口 token 会变**：`s`、`space_token`、`loginnameenc` 都可能过期；过期后重新从首页进智播课堂、重新复制参数即可。
8. **用浏览器 evaluate 抓取时**：`fetch` 带 `credentials: 'include'` 和 `AbortSignal.timeout(8000~15000)`；Node REPL 里写盘要用绝对路径（相对路径会落到 app 安装目录）；不要在 REPL 外层用 `let/const` 声明。
9. **隐私**：cookie、`loginname`（学号）、`loginnameenc`、原始响应 JSON 都不要提交；回放链接本身带凭证性质，不外传。

## 9. 增量核对（2026-12-23、2026-12-28 实测）

已有全量快照后，不要覆盖旧快照；重抓第 1–20 周周列表，与基线逐条对比状态即可：

- **匹配键**：课程名 + `date`/`skrq` + `periods`/`jc`。不要只用 `courseinfoid`，同名克隆课程的 ID 会在学期中途变化，同一门课可能两个 ID 都有记录。
- **变更判断**：基线不是 `status=3`、本次为 `3` → 新增已发布回放；本次 `status=1` → 直播中（不计入已发布，下次再抓可能变 `3`）。
- **本次观测**：2026-12-20 基线 180 条中 141 条已发布；2026-12-23 全量重抓仍为 180 条（无新增排课），已发布 147 条（+6，全部是第 15 周 `0 -> 3`），另有 1 条 `0 -> 1` 直播中，未开始由 38 降至 31 条，无回放仍 1 条。第 19–20 周无记录。
- **课程详情怎么抓**：只为「含新增已发布回放」的课程重跑 `getclassrecord` 翻页（本次 6 门课各 1 条新增），按上面匹配键找到新记录后取 `speechid`/`speechenc`/`ppturl`/`pcplayerurl`。
- **字幕与时长**：`get-transcript` 可直接用 `urllib` 取 JSON；时长直接 GET `ppturl` 的 m3u8，累加 `#EXTINF:` 秒数即可，不需要下载视频。新增 6 条均有平台字幕（217–692 条/节），未触发云端 ASR。
- **产物**：单独输出 `学习通上课记录_YYYY-MM-DD_增量.json`、`学习通新增回放_YYYY-MM-DD.csv` 与 `increment_summary.json`，保留旧基线不动，同时更新进度清单和 README。
- **2026-12-28 复测**：仍为 180 条（12 门课，无新增排课）；已发布回放 147 → 154（+7），其中 6 条 `0 -> 3`、1 条 `1 -> 3`（数字文化传播(选修) 2026-12-23 第10-12节，speechid 由 23903067 换为最终回放 23906825）；无直播中，未开始 31 → 25（第16周9、第17周12、第18周4），无回放仍 1 条。5 条抓到平台字幕（含 1 条稀疏 240 条/1842 字），2 条 `get-transcript` 返回 `[]`（待平台生成，课件时长已拿到）。注意直播结束后 `speechid` 可能变化，增量匹配用「课程名+日期+节次」而不是旧 speechid。
