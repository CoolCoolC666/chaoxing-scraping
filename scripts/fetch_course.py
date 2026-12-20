# -*- coding: utf-8 -*-
"""通用课堂笔记素材抓取：按 course_detail 原始 JSON 抓平台字幕、时长，输出 transcripts/sXX.json、sXX.txt、meta.json。

用法：py -3 fetch_course.py <course_detail.json 路径>
"""
import json, os, sys, urllib.request, datetime, time

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0"}


def get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def m3u8_duration(url):
    raw = get(url).decode("utf-8", "ignore")
    total, n = 0.0, 0
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            try:
                total += float(line[8:].split(",")[0]); n += 1
            except ValueError:
                pass
    return round(total, 1), n


def hms(t):
    t = int(t); return "%02d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60)


def main():
    raw_path = sys.argv[1]
    d = json.load(open(raw_path, encoding="utf-8"))
    recs = sorted([r for r in d["arry"] if r.get("speechid") and str(r.get("ppturl", "")).startswith("http")],
                  key=lambda r: (r["skrq"], int(str(r["jc"]).split("-")[0])))
    td = os.path.join(HERE, "transcripts"); os.makedirs(td, exist_ok=True)
    wd = "一二三四五六日"
    meta = {"course": {"name": d["course"]["name"], "teacher": d["course"]["teacher"], "jsgh": d["course"]["jsgh"],
                       "kcbh": d["course"]["kcbh"], "courseinfoid": d["course"]["courseinfoid"]}, "sessions": []}
    for i, r in enumerate(recs, 1):
        sid = "%02d" % i
        date = r["skrq"]
        s = {"idx": sid, "week": int(r["djz"]), "date": date, "weekday": "周" + wd[datetime.date.fromisoformat(date).weekday()],
             "periods": r["jc"], "classroom": r["skdd"], "speechid": str(r["speechid"]), "enc": r["speechenc"],
             "lessonid": r.get("lessonid"), "intro": r.get("introduction") or "", "ppt_url": r["ppturl"],
             "teacher_url": r.get("teacherurl", ""), "video_url": r.get("videourl", ""), "pc_url": r.get("pcplayerurl", ""),
             "source": "学习通智播课堂"}
        turl = "https://psp-zelda.chaoxing.com/vri-zelda/api/get-transcript?speechid=%s&enc=%s&type=" % (s["speechid"], s["enc"])
        tpath = os.path.join(td, "s%s.json" % sid)
        if not os.path.exists(tpath):
            for attempt in range(3):
                try:
                    open(tpath, "wb").write(get(turl, 40)); break
                except Exception as e:
                    print("transcript retry", sid, e, file=sys.stderr); time.sleep(3)
        try:
            tr = json.load(open(tpath, encoding="utf-8"))
            if not isinstance(tr, list):
                tr = []
        except Exception as e:
            print("bad transcript", sid, e, file=sys.stderr); tr = []
            json.dump([], open(tpath, "w", encoding="utf-8"))
        s["transcript_n"] = len(tr)
        s["transcript_first"] = tr[0]["start"] if tr else 0
        s["transcript_last"] = tr[-1]["end"] if tr else 0
        s["transcript_chars"] = sum(len(x.get("text", "")) for x in tr)
        try:
            dur, segs = m3u8_duration(s["ppt_url"]); s["ppt_duration"] = dur; s["ppt_segments"] = segs
        except Exception as e:
            s["ppt_duration"] = None; s["ppt_error"] = str(e)
        lines = ["[%s] %s" % (hms(x["start"]), (x.get("text") or "").strip()) for x in tr if (x.get("text") or "").strip()]
        open(os.path.join(HERE, "s%s.txt" % sid), "w", encoding="utf-8").write("\n".join(lines) + "\n")
        meta["sessions"].append(s)
        print(sid, date, s["weekday"], s["periods"], "tr=%d(%.0f-%.0f, %d字) dur=%s intro=%d" % (
            s["transcript_n"], s["transcript_first"], s["transcript_last"], s["transcript_chars"], s["ppt_duration"], len(s["intro"])))
    json.dump(meta, open(os.path.join(HERE, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved meta.json", len(recs), "sessions")


if __name__ == "__main__":
    main()
