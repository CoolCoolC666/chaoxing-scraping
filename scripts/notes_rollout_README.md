# 课堂笔记推广脚本说明

通用流程：

1. 从 `_work/course_detail/<courseinfoid>_<课程名>.json` 取原始课程记录。
2. 建工作目录 `_work/notes<课序号>/`，拷入本目录的 `fetch_course.py`、`grab_frames.py`、`build_note.py`、`verify_outline.py`。
3. 抓素材：`py -3 fetch_course.py <course_detail.json>`，输出 `transcripts/sXX.json`、`sXX.txt`、`meta.json`；`transcript_n=0` 的课节标记为待 whisper 复核。
4. 选帧：`py -3 grab_frames.py 01 --sheet 240 360 <近似时长-240>`，看联络图再 `Read` 单帧确认，避开长时间静止的标题页与签到二维码。
5. 写 `specs/sXX.json`，运行 `py -3 build_note.py 01` 生成 `drafts/s01.xml`。
6. `lark-cli docs +create --as user --doc-format xml --content '@./drafts/s01.xml' --parent-token <folder_token> --format json`，再 `docs +fetch --scope outline` 与 `verify_outline.py` 核验。
7. 目录文档与顶部导航同 AIGC 样板。

注意事项：

- `build_note.py` 读取同目录 `meta.json`，课程名/教师/课程编号取自 meta。
- spec 正文避免出现未转义的 `<`（如 `P<0.05` 会被飞书当成未知标签裁掉），写成「P 小于 0.05」。
- `grab_frames.py` 依赖 `imageio_ffmpeg` 与本机 ffmpeg；远程截帧只用 ppturl 纯 PPT 轨。
- 每篇写入后检查 create 返回的 `warnings`、`new_blocks` 图片数、`outline` h1 序列。
