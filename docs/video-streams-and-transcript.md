# 回放视频流、远程截帧与语音字幕（2026-12-20 实测；2026-12-23 补增量验证）

除了 `getclassrecord` 里的 `pcplayerurl` 回放页地址，每条已发布记录还直接带着学校点播服务器的 HLS 地址，配合 ffmpeg 可以在不整段下载的情况下截帧。

## 记录里和视频有关的字段

| 字段 | 内容 |
| --- | --- |
| `videourl` / `sourceurl` | 主视频流（m3u8） |
| `teacherurl` | 教师画面流：教室实拍，含教师、黑板、投影 |
| `ppturl` | 纯 PPT 录屏流，1920×1080，画面干净，适合做笔记配图 |
| `studenturl` | 学生席实拍流 |
| `speechid` / `speechenc` | 语音字幕接口用的参数 |

三路流都是普通 HLS（`#EXTM3U`，`#EXT-X-TARGETDURATION:15`，每段约 10 秒，一节约 520–630 段、总时长约 6300 秒），实测 m3u8 里没有 `#EXT-X-KEY`（不加密），直接 HTTP GET 即可，不需要 cookie。2026-12-20 从本机和云主机都能直连，云主机约 1.7 MB/s。点播地址属于学校内网资源，不要外传或提交到仓库。

## 远程截帧（不整段落盘）

```bash
# 取第 2400 秒处的一帧，实测 2–3 秒
ffmpeg -hide_banner -loglevel error -ss 2400 -i "<ppturl>" -frames:v 1 -q:v 3 frame_2400.jpg -y
```

- 整段视频约 1.6 GB/节，141 节全下载约 226 GB、按 1.7 MB/s 要 37 小时，云主机磁盘（约 9.5 GB 可用）也放不下，所以按时间点远程定位取帧更实际。
- `ffprobe -show_entries stream=codec_type,codec_name,width,height` 可先看流参数（video: h264 1920×1080，audio: aac）。
- 选图顺序不变：PPT 帧优先；讲到黑板板书、课堂互动时再补 `teacherurl` 帧。

## 语音字幕接口（免登录）

```text
GET https://psp-zelda.chaoxing.com/vri-zelda/api/get-transcript?speechid=<speechid>&enc=<speechenc>&type=
```

返回 JSON 数组：`[{"speaker":"teacher","start":1.9,"end":3.11,"text":"..."}]`。

- 实测一节 105 分钟：698 段、约 2.29 万字、覆盖 1.9–6287.9 秒，`speaker` 有 `teacher` 和 `student1`。
- 2026-12-20 从云主机直接 curl 可拿到，不需要 cookie；2026-12-23 在本机 Windows 用 Python `urllib` 直连也验证了 6 节新增回放，全部返回有效 JSON。
- 质量：整体可用，但有同音错字（如“提问题”转成“其问题”），人名、数字、术语要结合 PPT 画面校对。
- 时长：`ppturl` 的 m3u8 直接 GET 文本，累加所有 `#EXTINF:` 秒数即为总时长；不需要下载视频。新增 6 节实测 5694–9600 秒（约 95–160 分钟），与字幕首末时间基本对应。

## 本机 faster-whisper 参考速度

- 云主机：4 核 CPU、8 GB 内存、无 GPU；faster-whisper 1.2.1；`small`、`medium` 模型已缓存（`~/.cache/whisper_models`）。
- 实测 `small` + `int8` + 4 线程：300 秒音频用 53 秒，约 5.6 倍速；一节 105 分钟约 19 分钟，141 节单进程约 45 小时。
- 结论：批量归档先用平台字幕做底稿，疑点段落再用 whisper 局部复核；全量重转代价太高。
