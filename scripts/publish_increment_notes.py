# -*- coding: utf-8 -*-
"""增量发布课堂笔记到飞书：建文档 → 顶部导航 → 课程总目录换行 → 上一节补下一节 → 全文回读。

用法：python scripts/publish_increment_notes.py publish_config.json
配置字段：root/cli/catalog_base/doc_base/courses/order；courses 每项含 num/folder/catalog，order 每项含 course/session/kind(regular|anomaly)/transcript_label。
配置文件只放本地 _work，不要提交仓库。
"""
import json, os, re, shutil, subprocess, sys, time

def run(cli, args, w, out=None):
    txt = ''
    for attempt in range(5):
        r = subprocess.run([cli] + args, cwd=w, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        txt = r.stdout.decode('utf-8', 'replace')
        if out:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'w', encoding='utf-8').write(txt)
        if r.returncode == 0:
            try: return json.loads(txt)
            except Exception: pass
        print('retry', attempt, args[:4], txt[:240].replace('\n', ' '), flush=True)
        if '+create' in args: break
        time.sleep(3 + attempt * 3)
    print('CLI FAIL', args[:5], txt[:900], flush=True)
    raise SystemExit(1)

def fmt(sec):
    sec = int(round(float(sec)))
    return '%02d:%02d:%02d' % (sec // 3600, sec % 3600 // 60, sec % 60)

def main():
    cfg = json.load(open(sys.argv[1], encoding='utf-8'))
    ROOT = cfg['root']; LOG = cfg.get('logroot') or os.path.join(ROOT, 'inc_publish_logs')
    CLI = cfg.get('cli') or shutil.which('lark-cli')
    BASE = cfg.get('catalog_base', 'https://pcnggp61tm54.feishu.cn/docx/')
    for item in cfg['order']:
        course, idx, kind = item['course'], item['session'], item.get('kind', 'regular')
        c = cfg['courses'][course]; W = os.path.join(ROOT, c.get('dir') or course); n = int(idx)
        anomaly = kind == 'anomaly'; ld = os.path.join(LOG, course); os.makedirs(ld, exist_ok=True)
        meta = json.load(open(os.path.join(W, 'meta.json'), encoding='utf-8'))
        m = next(x for x in meta['sessions'] if x['idx'] == idx)
        spec = None if anomaly else json.load(open(os.path.join(W, 'specs', 's%s.json' % idx), encoding='utf-8'))
        cf = os.path.join(W, 'batch', 'create_s%s.json' % idx)
        if os.path.exists(cf):
            cr = json.load(open(cf, encoding='utf-8'))
        else:
            cr = run(CLI, ['docs', '+create', '--as', 'user', '--doc-format', 'xml', '--content', '@./drafts/s%s.xml' % idx, '--parent-token', c['folder'], '--format', 'json'], W, os.path.join(ld, 'create_s%s.json' % idx))
            os.makedirs(os.path.dirname(cf), exist_ok=True)
            json.dump(cr, open(cf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        doc = cr['data']['document']; did = doc['document_id']; url = doc.get('url') or ('https://pcnggp61tm54.feishu.cn/docx/' + did)
        print('CREATED', course, idx, did, url, 'new_blocks', len(doc.get('new_blocks', [])), flush=True)
        cat = run(CLI, ['docs', '+fetch', '--as', 'user', '--doc', c['catalog'], '--detail', 'with-ids', '--format', 'json'], W, os.path.join(ld, 'catalog_pre_s%s.json' % idx))
        xml = cat['data']['document']['content']
        rows = [r for r in re.findall(r'<tr>(.*?)</tr>', xml, re.S) if re.search(r'>第\s*\d+\s*节<', r)]
        prev_url = prevprev_url = None
        for row in rows:
            mm = re.search(r'>第\s*(\d+)\s*节<', row)
            lm = re.search(r'<a href="(https?://[^"]+/docx/[^"]+)"', row)
            if mm and lm:
                k = int(mm.group(1))
                if k == n - 1: prev_url = lm.group(1)
                if k == n - 2: prevprev_url = lm.group(1)
        cur = run(CLI, ['docs', '+fetch', '--as', 'user', '--doc', did, '--detail', 'with-ids', '--format', 'json'], W, os.path.join(ld, 'precheck_s%s.json' % idx))
        if ('返回课程 %s 总目录' % c['num']) not in cur['data']['document']['content']:
            nav = '<p>导航：<a href="%s%s">返回课程 %s 总目录</a>' % (BASE, c['catalog'], c['num'])
            if prev_url: nav += '｜上一节：<a href="%s">第 %d 节</a>' % (prev_url, n - 1)
            nav += '</p>'
            run(CLI, ['docs', '+update', '--as', 'user', '--doc', did, '--command', 'block_insert_after', '--block-id', '0', '--doc-format', 'xml', '--content', nav, '--format', 'json'], W, os.path.join(ld, 'nav_s%s.json' % idx))
        if ('href="%s"' % url) not in xml:
            tm = re.search(r'<table[^>]*\bid="([^"]+)"[^>]*>(.*?)</table>', xml, re.S)
            if not tm: raise SystemExit('NO TABLE ' + course)
            tid, inner = tm.group(1), tm.group(2)
            inner = re.sub(r'\s+id="[^"]*"', '', inner); inner = re.sub(r'\s+vertical-align="[^"]*"', '', inner)
            if anomaly:
                topic = '回放异常说明（空教室、无字幕）'; status = '异常登记：待确认停课/补录'; label = '第 %d 节异常说明' % n
            else:
                topic = spec['sections'][0]['title'] + '等'; status = '已完成：8 节、8 图、%s + 一图看懂' % item.get('transcript_label', '逐字稿'); label = '第 %d 节课堂笔记' % n
            newrow = '<tr><td><p>第 %d 节</p></td><td><p>%s（第 %s 周）</p></td><td><p>%s</p></td><td><p>%s</p></td><td><p>%s</p></td><td><p><a href="%s">%s</a></p></td></tr>' % (n, m['date'], m['week'], fmt(m.get('ppt_duration') or 0), topic, status, url, label)
            inner2 = inner.replace('</tbody>', newrow + '</tbody>', 1) if '</tbody>' in inner else inner + newrow
            tf = os.path.join(W, 'batch', 'cat_table_s%s.xml' % idx)
            open(tf, 'w', encoding='utf-8').write('<table>' + inner2 + '</table>')
            run(CLI, ['docs', '+update', '--as', 'user', '--doc', c['catalog'], '--command', 'block_replace', '--block-id', tid, '--doc-format', 'xml', '--content', '@./batch/cat_table_s%s.xml' % idx, '--format', 'json'], W, os.path.join(ld, 'catalog_replace_s%s.json' % idx))
        if prev_url:
            pid = prev_url.rsplit('/', 1)[-1]
            fr = run(CLI, ['docs', '+fetch', '--as', 'user', '--doc', pid, '--scope', 'keyword', '--keyword', '导航：', '--detail', 'with-ids', '--format', 'json'], W, os.path.join(ld, 'navfind_s%s.json' % idx))
            pm = None
            for mt in re.finditer(r'<p id="([^"]+)">(.*?)</p>', fr['data']['document']['content'], re.S):
                if '导航：' in mt.group(2): pm = mt; break
            if pm:
                pp_url = pp_lab = None
                for href, lab in re.findall(r'<a href="([^"]+)">([^<]*)</a>', pm.group(2)):
                    if '上一节' in lab: pp_url, pp_lab = href, lab.replace('上一节：', '').strip()
                if not pp_url and prevprev_url: pp_url, pp_lab = prevprev_url, '第 %d 节' % (n - 2)
                navp = '<p>导航：<a href="%s%s">返回课程 %s 总目录</a>' % (BASE, c['catalog'], c['num'])
                if pp_url: navp += '｜上一节：<a href="%s">%s</a>' % (pp_url, pp_lab)
                short = '回放异常说明' if anomaly else spec['sections'][0]['title']
                navp += '｜下一节：<a href="%s">第 %d 节 %s</a></p>' % (url, n, short)
                run(CLI, ['docs', '+update', '--as', 'user', '--doc', pid, '--command', 'block_replace', '--block-id', pm.group(1), '--doc-format', 'xml', '--content', navp, '--format', 'json'], W, os.path.join(ld, 'navup_s%s.json' % idx))
        fv = run(CLI, ['docs', '+fetch', '--as', 'user', '--doc', did, '--detail', 'with-ids', '--format', 'json'], W, os.path.join(ld, 'final_s%s.json' % idx))
        d = fv['data']['document']; c2 = d['content']
        chk = {'doc': did, 'url': url, 'rev': d.get('revision_id'), 'h1': c2.count('<h1 '), 'img': c2.count('<img '), 'html5': c2.count('<html5-block'), 'chars': len(c2), 'nav': ('返回课程 %s 总目录' % c['num']) in c2}
        fc = run(CLI, ['docs', '+fetch', '--as', 'user', '--doc', c['catalog'], '--detail', 'with-ids', '--format', 'json'], W, os.path.join(ld, 'catalog_final_s%s.json' % idx))
        cx = fc['data']['document']['content']
        chk['cat_rows'] = len([r for r in re.findall(r'<tr>(.*?)</tr>', cx, re.S) if re.search(r'>第\s*\d+\s*节<', r)]); chk['cat_hasurl'] = url in cx
        if prev_url:
            fr2 = run(CLI, ['docs', '+fetch', '--as', 'user', '--doc', prev_url.rsplit('/', 1)[-1], '--scope', 'keyword', '--keyword', '下一节', '--detail', 'with-ids', '--format', 'json'], W, os.path.join(ld, 'prev_final_s%s.json' % idx))
            chk['prev_nextlink'] = url in fr2['data']['document']['content']
        print('VERIFY', course, idx, json.dumps(chk, ensure_ascii=False), flush=True)
        json.dump(chk, open(os.path.join(ld, 'verify_s%s.json' % idx), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
