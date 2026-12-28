# -*- coding: utf-8 -*-
"""学习通智播课堂增量核对与素材采集。

用途：已有一次全量快照（baseline）后，重抓第 1-20 周周列表，找出状态变为
「已发布回放（3）」的新课节，并在已抓好的课程详情中定位这些课节，抓平台字幕、
课件流时长，输出增量汇总 JSON/CSV 与字幕文本。

用法：
  py -3 collect_increment.py \
    --baseline data/学习通上课记录_2026-2027-1.json \
    --weeks data/raw/increment_2026-12-23/weeks_1_20.json \
    --course-detail-dir data/raw/increment_2026-12-23/course_detail \
    --out-dir data/raw/increment_2026-12-23 \
    --fetched 2026-12-23

约定：
- baseline 为 normalize_export.py 输出的 JSON（courses[].records[]，含 name/date/periods/status）。
- weeks 为 chaoxing.fetchWeeks 的结果（数组或 {fetchedAt, weeks:[...]}）；每条含
  name/date/periods/status/speechid/speechenc/pcplayerurl/min...
- course_detail_dir 里是 {course, arry} 结构的课程详情 JSON；只对含新增已发布回放的课程抓详情即可。
- 匹配键为 课程名 + skrq/date + jc/periods（同名克隆课程 ID 会变化，不能只用 courseinfoid）。
- status: 3=已发布回放，1=直播中，0=未开始，-1=无回放。
- 平台字幕和 m3u8 时长在当前网络下可免登录直连；若网络不可达，可回到回放页用
  chaoxing.fetchTranscript 或 ffprobe。
"""
import argparse
import collections
import csv
import datetime
import json
import os
import re
import sys
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}
WD = "一二三四五六日"


def norm(v):
    return str(v if v is not None else "").strip()


def key_of(name, date, periods):
    return "|".join((norm(name), norm(date), norm(periods)))


def status_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return 0


def get_bytes(url, timeout=40):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_transcript(speechid, enc, out_path, timeout=40, retries=2):
    url = ("https://psp-zelda.chaoxing.com/vri-zelda/api/get-transcript"
           "?speechid=%s&enc=%s&type=" % (speechid, enc))
    last_err = None
    for attempt in range(retries + 1):
        try:
            data = get_bytes(url, timeout=timeout)
            if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
                with open(out_path, "wb") as f:
                    f.write(data)
            with open(out_path, "r", encoding="utf-8") as f:
                tr = json.load(f)
            return tr if isinstance(tr, list) else [], None
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
            if attempt < retries:
                time.sleep(2)
    if not os.path.exists(out_path):
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("[]")
    return [], last_err


def m3u8_duration(url, timeout=40):
    raw = get_bytes(url, timeout=timeout).decode("utf-8", "ignore")
    total, n = 0.0, 0
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            try:
                total += float(line[8:].split(",")[0])
                n += 1
            except ValueError:
                pass
    return round(total, 1), n


def hms(t):
    t = int(float(t or 0))
    return "%02d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60)


def safe_name(s):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", s).strip("_")


def load_baseline(path):
    d = json.load(open(path, encoding="utf-8"))
    recs = []
    counts = collections.Counter()
    for c in d.get("courses", []):
        name = c.get("name") or c.get("course")
        for r in c.get("records", []):
            st = status_int(r.get("status"))
            counts[st] += 1
            recs.append({
                "name": name,
                "date": r.get("date") or r.get("skrq"),
                "periods": r.get("periods") or r.get("jc"),
                "status": st,
            })
    return {
        "date": d.get("fetchedAt") or d.get("fetched_at") or "",
        "total": len(recs),
        "published": counts.get(3, 0),
        "live": counts.get(1, 0),
        "unstarted": counts.get(0, 0),
        "no_replay": counts.get(-1, 0),
        "published_keys": {key_of(r["name"], r["date"], r["periods"]) for r in recs if r["status"] == 3},
        "status_by_key": {key_of(r["name"], r["date"], r["periods"]): r["status"] for r in recs},
        "records": recs,
    }


def load_weeks(path):
    d = json.load(open(path, encoding="utf-8"))
    weeks = d.get("weeks", d) if isinstance(d, dict) else d
    recs = []
    for w in weeks:
        week_no = w.get("week")
        for r in w.get("list", []):
            r = dict(r)
            r["week"] = int(r.get("week") or week_no or 0)
            r["status"] = status_int(r.get("status"))
            r["date"] = norm(r.get("date") or r.get("skrq"))
            r["periods"] = norm(r.get("periods") or r.get("jc"))
            r["name"] = norm(r.get("name"))
            r["speechid"] = norm(r.get("speechid"))
            r["speechenc"] = norm(r.get("speechenc"))
            r["pcplayerurl"] = norm(r.get("pcplayerurl"))
            recs.append(r)
    return recs


def load_course_details(detail_dir):
    idx = {}
    if not detail_dir or not os.path.isdir(detail_dir):
        return idx
    for fn in sorted(os.listdir(detail_dir)):
        if not fn.endswith(".json"):
            continue
        try:
            d = json.load(open(os.path.join(detail_dir, fn), encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        c = d.get("course", {})
        name = c.get("name") or d.get("name") or ""
        for r in d.get("arry", []):
            k = key_of(name, r.get("skrq"), r.get("jc"))
            idx[k] = r
    return idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--weeks", required=True)
    ap.add_argument("--course-detail-dir", default="")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--fetched", default=datetime.date.today().isoformat())
    ap.add_argument("--skip-media", action="store_true", help="只做状态对比，不抓字幕与时长")
    args = ap.parse_args()

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    td = os.path.join(out_dir, "transcripts")
    os.makedirs(td, exist_ok=True)

    base = load_baseline(args.baseline)
    cur = load_weeks(args.weeks)
    details = load_course_details(args.course_detail_dir)

    counts = collections.Counter(r["status"] for r in cur)
    unstarted_by_week = collections.Counter(r["week"] for r in cur if r["status"] == 0)
    cur_pub = collections.Counter(r["name"] for r in cur if r["status"] == 3)
    base_pub = collections.Counter()
    for r in base["records"]:
        if r["status"] == 3:
            base_pub[r["name"]] += 1

    new_pub = [r for r in cur if r["status"] == 3 and key_of(r["name"], r["date"], r["periods"]) not in base["published_keys"]]
    new_pub.sort(key=lambda r: (r["date"], r["week"], r["name"], r["periods"]))
    live = [r for r in cur if r["status"] == 1]

    sessions = []
    for r in new_pub:
        k = key_of(r["name"], r["date"], r["periods"])
        det = details.get(k, {})
        speechid = norm(det.get("speechid") or r.get("speechid"))
        enc = norm(det.get("speechenc") or r.get("speechenc"))
        pc = norm(det.get("pcplayerurl") or r.get("pcplayerurl"))
        ppt = norm(det.get("ppturl"))
        slug = safe_name("%s_%s_%s" % (r["name"], r["date"], r["periods"]))
        tpath = os.path.join(td, slug + ".json")
        tr, err = [], None
        dur = segs = None
        if not args.skip_media and speechid and enc:
            tr, err = fetch_transcript(speechid, enc, tpath)
        if not args.skip_media and ppt:
            try:
                dur, segs = m3u8_duration(ppt)
            except Exception as e:  # noqa: BLE001
                err = ((err + "; ") if err else "") + "ppt:" + str(e)
        elif ppt:
            pass
        lines = []
        for x in tr:
            txt = (x.get("text") or "").strip()
            if txt:
                lines.append("[%s] %s" % (hms(x.get("start")), txt))
        if not args.skip_media:
            with open(os.path.join(td, slug + ".txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + ("\n" if lines else ""))
        day = datetime.date.fromisoformat(r["date"]) if r.get("date") else None
        sessions.append({
            "course": r["name"],
            "courseinfoid": r.get("courseinfoid"),
            "teacher": r.get("teacher") or (det.get("jsxm") if det else ""),
            "week": r.get("week"),
            "date": r.get("date"),
            "weekday": "周" + WD[day.weekday()] if day else "",
            "periods": r.get("periods"),
            "classroom": r.get("classroom") or r.get("skdd") or "",
            "speechid": speechid,
            "transcript_n": len(tr),
            "transcript_chars": sum(len(x.get("text") or "") for x in tr),
            "transcript_first": tr[0].get("start", 0) if tr else 0,
            "transcript_last": tr[-1].get("end", 0) if tr else 0,
            "ppt_duration": dur,
            "ppt_segments": segs,
            "intro_len": len(det.get("introduction") or ""),
            "pcplayerurl": pc,
            "transcript_file": os.path.relpath(tpath, os.path.dirname(out_dir)) if tr else "",
            "transcript_status": "已抓取" if tr else "平台字幕返回空数组（待平台生成）",
            "error": err,
        })

    per_course = []
    for name in sorted(set(base_pub) | set(cur_pub)):
        if cur_pub[name] != base_pub[name]:
            per_course.append({"course": name, "baseline_published": base_pub[name],
                               "current_published": cur_pub[name], "delta": cur_pub[name] - base_pub[name]})
    per_course.sort(key=lambda x: (-x["delta"], x["course"]))

    base_status = base.get("status_by_key", {})
    unstarted_to_published = sum(1 for r in new_pub if base_status.get(key_of(r["name"], r["date"], r["periods"])) == 0)
    live_to_published = sum(1 for r in new_pub if base_status.get(key_of(r["name"], r["date"], r["periods"])) == 1)
    unstarted_to_live = sum(1 for r in live if base_status.get(key_of(r["name"], r["date"], r["periods"])) == 0)
    summary = {
        "generated": args.fetched,
        "baseline": {k: base[k] for k in ("date", "total", "published", "live", "unstarted", "no_replay")},
        "current": {"total": len(cur), "published": counts.get(3, 0), "live": counts.get(1, 0),
                    "unstarted": counts.get(0, 0), "no_replay": counts.get(-1, 0)},
        "delta": {"new_published": len(sessions), "new_live": len(live),
                  "unstarted_to_published": unstarted_to_published,
                  "live_to_published": live_to_published,
                  "unstarted_to_live": unstarted_to_live},
        "new_published_sessions": sessions,
        "live_sessions": [{"course": r["name"], "date": r["date"], "periods": r["periods"],
                           "week": r["week"], "speechid": r["speechid"], "pcplayerurl": r["pcplayerurl"]} for r in live],
        "unstarted_by_week": {str(k): int(v) for k, v in sorted(unstarted_by_week.items())},
        "per_course_published_delta": per_course,
        "note": "baseline 为旧快照；current 为本次周列表全量重抓；只把状态 3 且不在 baseline 已发布集合里的课节计为新增已发布回放。",
    }
    json.dump(summary, open(os.path.join(out_dir, "increment_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    cols = ["course", "teacher", "week", "date", "weekday", "periods", "classroom", "courseinfoid",
            "speechid", "transcript_n", "transcript_chars", "ppt_duration", "pcplayerurl"]
    with open(os.path.join(out_dir, "new_published.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for s in sessions:
            w.writerow(s)

    print(json.dumps({"current": summary["current"], "delta": summary["delta"],
                      "unstarted_by_week": summary["unstarted_by_week"],
                      "sessions": [{k: s[k] for k in ("course", "date", "periods", "transcript_n", "ppt_duration", "error")} for s in sessions]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
