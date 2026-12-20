#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「上课记录」接口的原始 JSON 规整成 CSV / JSON。

输入目录里每个 *.json 为一门课，结构：{"course": {courseinfoid, enc, name, teacher, jsgh, kcbh}, "arry": [...]}
（arry 就是 getclassrecord 返回的 data.arry 原样数组）。

用法示例：
  python normalize_export.py data/course_detail -o out/学习通上课记录.csv --json out/学习通上课记录.json \
      --list-json data/raw/list_all_weeks.json --order order.json --clones clones.json \
      --semester "2026-2027学年第1学期" --semester-tag 2026-2027-1 --fetched 2026-12-20
"""
import argparse
import csv
import datetime
import glob
import json
import os
import re
import sys

STATUS_LABEL = {3: "已发布", 0: "未开始", -1: "无回放"}
WEEKDAYS = "一二三四五六日"


def jc_start(jc):
    m = re.match(r"\s*(\d+)", str(jc or ""))
    return int(m.group(1)) if m else 0


def load_list_meta(path):
    """从周列表原始文件里补全学院 / 课程类别 / 课程性质。"""
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        weeks = json.load(fh)
    meta = {}
    for w in weeks if isinstance(weeks, list) else weeks.get("weeks", []):
        for r in w.get("list", []):
            cid = int(r["courseinfoid"])
            if cid not in meta:
                meta[cid] = {
                    "department": r.get("departmentname") or r.get("department") or "",
                    "kclb": r.get("kclb") or "",
                    "kcxz": r.get("kcxz") or "",
                    "kccc": r.get("kccc") or "",
                    "jxbmc": r.get("jxbmc") or "",
                }
    return meta


def main():
    ap = argparse.ArgumentParser(description="学习通上课记录：课程详情 JSON → CSV/JSON")
    ap.add_argument("detail_dir", help="课程详情 JSON 目录（每门课一个 {course, arry} 文件）")
    ap.add_argument("-o", "--out-csv", default="学习通上课记录.csv")
    ap.add_argument("--json", dest="out_json", default="", help="同时输出规整 JSON 的路径")
    ap.add_argument("--list-json", default="", help="周列表原始汇总（可选，用来补开课学院/课程性质）")
    ap.add_argument("--order", default="", help='课程名→序号 的 JSON（可选），如 {"军事理论": "04"}')
    ap.add_argument("--clones", default="", help='克隆课程映射的 JSON（可选），如 {"军事理论": 1302235}')
    ap.add_argument("--semester", default="")
    ap.add_argument("--semester-tag", default="")
    ap.add_argument("--fetched", default=datetime.date.today().isoformat())
    args = ap.parse_args()

    order_map = json.load(open(args.order, encoding="utf-8")) if args.order else {}
    clone_map = json.load(open(args.clones, encoding="utf-8")) if args.clones else {}
    list_meta = load_list_meta(args.list_json)

    files = sorted(glob.glob(os.path.join(args.detail_dir, "*.json")))
    if not files:
        sys.exit("没有找到课程详情 JSON：" + args.detail_dir)

    courses = []
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        if not isinstance(d, dict) or "course" not in d or "arry" not in d:
            print("跳过不符合 {course, arry} 结构的文件：" + f, file=sys.stderr)
            continue
        c = d["course"]
        cid = int(c["courseinfoid"])
        m = list_meta.get(cid, {})
        recs = []
        for r in d["arry"]:
            status = int(r.get("status", 0))
            date = str(r.get("skrq") or "")
            wd = datetime.date.fromisoformat(date).weekday() if date else 0
            intro = (r.get("introduction") or "").strip()
            recs.append({
                "week": int(r.get("djz") or 0),
                "date": date,
                "weekday": "周" + WEEKDAYS[wd],
                "periods": str(r.get("jc") or ""),
                "classroom": str(r.get("skdd") or ""),
                "status": status,
                "status_label": STATUS_LABEL.get(status, str(status)),
                "speechid": r.get("speechid") or "",
                "replay_url": (r.get("pcplayerurl") or "") if status == 3 else "",
                "intro": intro if status == 3 else "",
            })
        recs.sort(key=lambda x: (x["date"], jc_start(x["periods"]), x["periods"]))
        name = c.get("name") or os.path.splitext(os.path.basename(f))[0]
        courses.append({
            "name": name,
            "courseinfoid": cid,
            "enc": c.get("enc") or c.get("courseinfoenc") or "",
            "teacher": c.get("teacher") or "",
            "jsgh": str(c.get("jsgh") or ""),
            "kcbh": str(c.get("kcbh") or ""),
            "department": c.get("department") or m.get("department", ""),
            "kclb": m.get("kclb", ""),
            "kcxz": m.get("kcxz", ""),
            "kccc": m.get("kccc", ""),
            "clone_courseinfoid": clone_map.get(name),
            "n_total": len(recs),
            "n_pub": sum(1 for x in recs if x["status"] == 3),
            "n_wait": sum(1 for x in recs if x["status"] == 0),
            "n_none": sum(1 for x in recs if x["status"] == -1),
            "n_intro": sum(1 for x in recs if x["intro"]),
            "first_date": recs[0]["date"] if recs else "",
            "last_date": recs[-1]["date"] if recs else "",
            "records": recs,
        })

    courses.sort(key=lambda c: (c["name"] not in order_map, list(order_map).index(c["name"]) if c["name"] in order_map else 0, c["courseinfoid"]))
    for i, c in enumerate(courses):
        c["order"] = order_map.get(c["name"], "%02d" % (i + 1))
    courses.sort(key=lambda c: c["order"])

    # CSV
    os.makedirs(os.path.dirname(os.path.abspath(args.out_csv)) or ".", exist_ok=True)
    with open(args.out_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["课程序号", "课程", "教师", "课程编号", "周次", "日期", "星期", "节次", "教室", "状态", "视频简介", "回放链接"])
        for c in courses:
            for r in c["records"]:
                w.writerow([c["order"], c["name"], c["teacher"], c["kcbh"], r["week"], r["date"], r["weekday"],
                            r["periods"], r["classroom"], r["status_label"], r["intro"], r["replay_url"]])
    print("CSV:", args.out_csv)

    # JSON（build_feishu_xml.py 的输入）
    if args.out_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_json)) or ".", exist_ok=True)
        out = {
            "semester": args.semester,
            "semesterTag": args.semester_tag,
            "fetchedAt": args.fetched,
            "source": "学习通智播课堂 我的课程 → 课程详情 → 上课记录",
            "courses": courses,
        }
        with open(args.out_json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
        print("JSON:", args.out_json)

    tot = sum(c["n_total"] for c in courses)
    print("合计: %d 门课 %d 条（已发布 %d / 未开始 %d / 无回放 %d / 有简介 %d）" % (
        len(courses), tot, sum(c["n_pub"] for c in courses), sum(c["n_wait"] for c in courses),
        sum(c["n_none"] for c in courses), sum(c["n_intro"] for c in courses)))


if __name__ == "__main__":
    main()
