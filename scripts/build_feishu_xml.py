#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成飞书云文档 XML 草稿（配合 lark-cli docs +create --doc-format xml 使用）。

输入：normalize_export.py --json 产出的规整 JSON。

  每门课一篇：
    python build_feishu_xml.py courses 学习通上课记录.json --out-dir out/xml --semester-tag 2026-2027-1 --fetch-date 2026-12-20
  总目录（先创建课程文档、把返回的 url 写成 links.json：{"课程名": "https://.../docx/xxx"}）：
    python build_feishu_xml.py toc 学习通上课记录.json --out-file out/xml/00_总目录.xml --links links.json --semester-tag 2026-2027-1 --fetch-date 2026-12-20
"""
import argparse
import datetime
import json
import os
import re
import sys

STATUS_BG = {3: "light-green", 0: "light-gray", -1: "light-orange"}
STATUS_LABEL = {3: "已发布", 0: "未开始", -1: "无回放"}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def safe_filename(s):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", str(s)).strip("_") or "doc"


def counts(c):
    recs = c["records"]
    return {
        "n_total": len(recs),
        "n_pub": sum(1 for x in recs if x["status"] == 3),
        "n_wait": sum(1 for x in recs if x["status"] == 0),
        "n_none": sum(1 for x in recs if x["status"] == -1),
        "n_intro": sum(1 for x in recs if x.get("intro")),
    }


def course_title(c, tag):
    return "%s-%s｜学习通上课记录（%s）" % (c["order"], c["name"], tag)


def build_course_xml(c, tag, fetch_date):
    k = counts(c)
    lines = []
    lines.append("<title>%s</title>" % esc(course_title(c, tag)))
    lines.append("<table>")
    lines.append('<colgroup><col width="92"/><col width="300"/><col width="92"/><col width="336"/></colgroup>')
    lines.append("<tbody>")
    lines.append('<tr><td background-color="light-gray"><p>教师</p></td><td><p>%s（工号 %s）</p></td><td background-color="light-gray"><p>课程编号</p></td><td><p>%s</p></td></tr>'
                 % (esc(c.get("teacher", "")), esc(c.get("jsgh", "")), esc(c.get("kcbh", ""))))
    lines.append('<tr><td background-color="light-gray"><p>开课学院</p></td><td><p>%s</p></td><td background-color="light-gray"><p>课程性质</p></td><td><p>%s · %s</p></td></tr>'
                 % (esc(c.get("department", "") or "—"), esc(c.get("kcxz", "") or "—"), esc(c.get("kclb", "") or "—")))
    count_txt = "%d 条（已发布回放 %d" % (k["n_total"], k["n_pub"])
    if k["n_none"]:
        count_txt += " · 无回放 %d" % k["n_none"]
    if k["n_wait"]:
        count_txt += " · 未开始 %d" % k["n_wait"]
    count_txt += "）"
    lines.append('<tr><td background-color="light-gray"><p>课节记录</p></td><td><p>%s</p></td><td background-color="light-gray"><p>视频简介</p></td><td><p>%d 条</p></td></tr>'
                 % (esc(count_txt), k["n_intro"]))
    lines.append("</tbody></table>")
    lines.append("<p>数据来源：学习通智播课堂「我的课程 → 课程详情 → 上课记录」，抓取日期 %s。回放链接需登录学习通账号打开。</p>" % esc(fetch_date))
    lines.append("<h1>课节一览</h1>")
    lines.append("<table>")
    lines.append('<colgroup><col width="58"/><col width="104"/><col width="62"/><col width="66"/><col width="74"/><col width="82"/><col width="374"/></colgroup>')
    lines.append('<thead><tr><th background-color="light-gray"><p>周次</p></th><th background-color="light-gray"><p>日期</p></th><th background-color="light-gray"><p>节次</p></th><th background-color="light-gray"><p>教室</p></th><th background-color="light-gray"><p>状态</p></th><th background-color="light-gray"><p>回放</p></th><th background-color="light-gray"><p>视频简介</p></th></tr></thead>')
    lines.append("<tbody>")
    for r in c["records"]:
        wk = "第%d周" % r["week"]
        date_cell = "%s<br/>%s" % (esc(r["date"]), esc(r["weekday"]))
        jc = "%s节" % esc(r["periods"]) if r["periods"] else "—"
        room = esc(r["classroom"]) if r["classroom"] else "—"
        st = r.get("status_label") or STATUS_LABEL.get(r["status"], str(r["status"]))
        if r["status"] == 3 and r.get("replay_url"):
            play = '<a href="%s">观看回放</a>' % esc(r["replay_url"])
        else:
            play = "—"
        if r.get("intro"):
            intro = esc(r["intro"])
        elif r["status"] == 0:
            intro = "—"
        else:
            intro = "暂无（平台未生成）"
        lines.append('<tr><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top" background-color="%s"><p>%s</p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%s</p></td></tr>'
                     % (esc(wk), date_cell, jc, room, STATUS_BG.get(r["status"], "light-gray"), esc(st), play, intro))
    lines.append("</tbody></table>")

    # 备注：非常规上课日
    wd_count = {}
    for r in c["records"]:
        wd_count[r["weekday"]] = wd_count.get(r["weekday"], 0) + 1
    if wd_count:
        normal_wd = max(wd_count, key=wd_count.get)
        odd = [r for r in c["records"] if r["weekday"] != normal_wd]
        if odd:
            odd_txt = "、".join("%s（%s，第%d周 %s节）" % (r["date"], r["weekday"], r["week"], r["periods"]) for r in odd)
            lines.append("<p>注：非常规上课日的课节：%s；其余课节都在%s。</p>" % (esc(odd_txt), esc(normal_wd)))
    # 备注：克隆课程
    if c.get("clone_courseinfoid"):
        lines.append("<p>注：智播课堂里本课有两个课程 ID（%s 与 %s），两边的上课记录、回放 speechid 与视频简介逐条一致，属同一门课的重复条目，本篇合并为一篇。</p>"
                     % (esc(c["courseinfoid"]), esc(c["clone_courseinfoid"])))
    return "\n".join(lines) + "\n"


def build_toc_xml(data, links, tag, fetch_date, extra_notes):
    courses = data["courses"]
    tot = {"n": sum(counts(c)["n_total"] for c in courses), "pub": sum(counts(c)["n_pub"] for c in courses),
           "wait": sum(counts(c)["n_wait"] for c in courses), "none": sum(counts(c)["n_none"] for c in courses),
           "intro": sum(counts(c)["n_intro"] for c in courses)}
    semester = data.get("semester") or tag
    lines = []
    lines.append("<title>00-总目录｜学习通上课记录（%s）</title>" % esc(tag))
    lines.append("<p>本目录归档学习通「智播课堂」%s的 %d 门课、%d 条上课记录，抓取日期 %s。每门课一篇文档，点课程名进入。</p>"
                 % (esc(semester), len(courses), tot["n"], esc(fetch_date)))
    p2 = "%d 条记录里，%d 条已发布回放，%d 条未开始" % (tot["n"], tot["pub"], tot["wait"])
    if tot["none"]:
        none_items = []
        for c in courses:
            for r in c["records"]:
                if r["status"] == -1:
                    none_items.append("%s 第%d周 %s 第%s节" % (c["name"], r["week"], r["date"], r["periods"]))
        p2 += "，%d 条已到上课日期但平台没有回放（%s）" % (tot["none"], "、".join(none_items))
    p2 += "；%d 条课节带有平台生成的视频简介（AI 摘要）。" % tot["intro"]
    lines.append("<p>%s</p>" % esc(p2))

    # 课程总表
    lines.append("<h1>课程总表</h1>")
    lines.append("<table>")
    lines.append('<colgroup><col width="52"/><col width="178"/><col width="70"/><col width="86"/><col width="56"/><col width="86"/><col width="70"/><col width="190"/></colgroup>')
    lines.append('<thead><tr><th background-color="light-gray"><p>序号</p></th><th background-color="light-gray"><p>课程</p></th><th background-color="light-gray"><p>教师</p></th><th background-color="light-gray"><p>课程编号</p></th><th background-color="light-gray"><p>课节</p></th><th background-color="light-gray"><p>已发布回放</p></th><th background-color="light-gray"><p>视频简介</p></th><th background-color="light-gray"><p>起止日期</p></th></tr></thead>')
    lines.append("<tbody>")
    for c in courses:
        k = counts(c)
        url = links.get(c["name"])
        if not url:
            sys.exit("links 里缺少课程「%s」的文档链接" % c["name"])
        lines.append('<tr><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p><a href="%s">%s-%s</a></p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%s ~ %s</p></td></tr>'
                     % (esc(c["order"]), esc(url), esc(c["order"]), esc(c["name"]), esc(c.get("teacher", "")), esc(c.get("kcbh", "")),
                        k["n_total"], k["n_pub"], k["n_intro"], esc(c.get("first_date", "")), esc(c.get("last_date", ""))))
    lines.append("</tbody></table>")

    # 学期周历
    weeks = {}
    for c in courses:
        for r in c["records"]:
            w = weeks.setdefault(r["week"], {"n": 0, "pub": 0, "wait": 0, "none": 0, "intro": 0})
            w["n"] += 1
            w["intro"] += 1 if r.get("intro") else 0
            key = {3: "pub", 0: "wait", -1: "none"}.get(r["status"])
            if key:
                w[key] += 1
    start0 = None
    for c in courses:
        for r in c["records"]:
            d = datetime.date.fromisoformat(r["date"])
            mon = d - datetime.timedelta(days=d.weekday() + 7 * (r["week"] - 1))
            start0 = mon if start0 is None else min(start0, mon)
    lines.append("<h1>学期周历</h1>")
    lines.append("<p>课节按平台标注的授课周次归入当周（第1周从 %s 周一起算），调课、补录的课节算在其标注的周次里。</p>" % (start0.isoformat() if start0 else "—"))
    lines.append("<table>")
    lines.append('<colgroup><col width="64"/><col width="190"/><col width="66"/><col width="90"/><col width="72"/><col width="66"/><col width="80"/></colgroup>')
    lines.append('<thead><tr><th background-color="light-gray"><p>周次</p></th><th background-color="light-gray"><p>日期范围</p></th><th background-color="light-gray"><p>课节数</p></th><th background-color="light-gray"><p>已发布回放</p></th><th background-color="light-gray"><p>未开始</p></th><th background-color="light-gray"><p>无回放</p></th><th background-color="light-gray"><p>视频简介</p></th></tr></thead>')
    lines.append("<tbody>")
    for wk in sorted(weeks):
        s = start0 + datetime.timedelta(days=7 * (wk - 1))
        e = s + datetime.timedelta(days=6)
        rng = "%s ~ %s" % (s.isoformat(), e.strftime("%m-%d") if s.year == e.year else e.isoformat())
        w = weeks[wk]
        lines.append('<tr><td vertical-align="top"><p>第%d周</p></td><td vertical-align="top"><p>%s</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%d</p></td><td vertical-align="top"><p>%d</p></td></tr>'
                     % (wk, rng, w["n"], w["pub"], w["wait"], w["none"], w["intro"]))
    lines.append("</tbody></table>")

    # 口径与说明
    lines.append("<h1>口径与说明</h1>")
    lines.append("<ul>")
    lines.append("<li>状态：已发布＝平台已生成回放，可点「观看回放」；未开始＝已排课、还没上课；无回放＝已到上课日期、平台没有录播。</li>")
    zero_intro = [c["name"] for c in courses if counts(c)["n_intro"] == 0]
    b_intro = "视频简介：平台为课节生成的 AI 摘要，原文照录；「暂无（平台未生成）」表示该课节没有简介。"
    if zero_intro:
        b_intro += "整门没有简介的课：%s。" % "、".join(zero_intro)
    lines.append("<li>%s</li>" % esc(b_intro))
    lines.append("<li>回放链接：指向 psp-zelda.chaoxing.com 的回放页，需要登录学习通账号观看。</li>")
    clones = [c["name"] for c in courses if c.get("clone_courseinfoid")]
    if clones:
        lines.append("<li>重复课程：%s 在智播课堂里各有两个课程 ID，逐条核对回放 speechid 和视频简介完全一致，按一门课合并归档。</li>" % esc("、".join(clones)))
    for n in (extra_notes or []):
        if n.strip():
            lines.append("<li>%s</li>" % esc(n.strip()))
    if tot["wait"]:
        wait_weeks = sorted({r["week"] for c in courses for r in c["records"] if r["status"] == 0})
        lines.append("<li>后续更新：第%d到%d周的 %d 条课节目前是「未开始」，开课后平台会补上回放和视频简介，需要时重新抓取更新。</li>"
                     % (wait_weeks[0], wait_weeks[-1], tot["wait"]))
    lines.append("</ul>")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="生成飞书云文档 XML 草稿")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("courses")
    p1.add_argument("input", help="normalize_export.py --json 产出的 JSON")
    p1.add_argument("--out-dir", required=True)
    p1.add_argument("--semester-tag", required=True)
    p1.add_argument("--fetch-date", default="")
    p2 = sub.add_parser("toc")
    p2.add_argument("input")
    p2.add_argument("--out-file", required=True)
    p2.add_argument("--links", required=True, help='JSON：{"课程名": "文档 url"}')
    p2.add_argument("--semester-tag", required=True)
    p2.add_argument("--fetch-date", default="")
    p2.add_argument("--extra-notes", default="", help="追加到「口径与说明」的条目，一行一条")
    args = ap.parse_args()

    data = json.load(open(args.input, encoding="utf-8"))
    fetch_date = args.fetch_date or data.get("fetchedAt") or datetime.date.today().isoformat()
    tag = args.semester_tag

    if args.cmd == "courses":
        os.makedirs(args.out_dir, exist_ok=True)
        for c in data["courses"]:
            fn = os.path.join(args.out_dir, "%s_%s.xml" % (c["order"], safe_filename(c["name"])))
            with open(fn, "w", encoding="utf-8") as fh:
                fh.write(build_course_xml(c, tag, fetch_date))
            k = counts(c)
            print("XML", fn, "records", k["n_total"], "pub", k["n_pub"], "intro", k["n_intro"])
    else:
        links = json.load(open(args.links, encoding="utf-8"))
        extra = [x for x in args.extra_notes.splitlines() if x.strip()]
        xml = build_toc_xml(data, links, tag, fetch_date, extra)
        os.makedirs(os.path.dirname(os.path.abspath(args.out_file)) or ".", exist_ok=True)
        with open(args.out_file, "w", encoding="utf-8") as fh:
            fh.write(xml)
        print("TOC", args.out_file, os.path.getsize(args.out_file))


if __name__ == "__main__":
    main()
