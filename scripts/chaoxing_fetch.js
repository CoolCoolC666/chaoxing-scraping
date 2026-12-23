/*
 * 学习通「智播课堂」抓取脚本（2026-12 实测；2026-12-23 增补增量抓取）
 *
 * 用法：在已登录的智播课堂列表页（https://fanyalubodata.fanya.chaoxing.com/starcloud/list?...）
 * 打开 DevTools Console，整段粘贴本文件，然后：
 *
 *   const p       = chaoxing.readPageParams(); // 从页面隐藏 input 读取 fid/xn/xq/loginname/loginnameenc
 *   const weeks   = await chaoxing.fetchWeeks(p);
 *   const arry    = await chaoxing.fetchCourseRecords({ ...p, jsgh: '13023', kcbh: '20190005', enc: '<courseinfoenc>', id: 1302242 });
 *   chaoxing.saveJson('1302242_军事理论.json', { course: { courseinfoid: 1302242, enc: '<courseinfoenc>', name: '军事理论', teacher: '夏文来', jsgh: '13023', kcbh: '20190005' }, arry });
 *
 * 增量重抓：重新 fetchWeeks 第 1-20 周，与旧快照对比 status；0 -> 3 为新增已发布回放，
 * 0 -> 1 为直播中。只对含新增已发布回放的课程重抓 fetchCourseRecords，再运行
 * scripts/collect_increment.py 抓字幕与时长并生成增量汇总。
 *
 * 语音字幕（跨域，浏览器里必须先把 pcplayerurl 回放页打开，在回放页 Console 里调用）：
 *   await chaoxing.fetchTranscript({ speechid: '17871748', enc: '<speechenc>' });
 *
 * loginname / loginnameenc：页面隐藏 input 或 Network 面板里任意一次 getmodellist-data 请求的 Form Data，别提交到仓库。
 */
(() => {
  const TIMEOUT = 15000;

  async function postForm(path, params, timeout = TIMEOUT) {
    const res = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams(params),
      credentials: 'include',
      signal: AbortSignal.timeout(timeout),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status} ${path}`);
    return res.json();
  }

  async function getJson(url, timeout = TIMEOUT) {
    const res = await fetch(url, {
      credentials: 'include',
      signal: AbortSignal.timeout(timeout),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status} ${url}`);
    return res.json();
  }

  /* 周列表：一周一页（服务端每页 10 条），自动翻页 */
  async function fetchWeekPage(o) {
    const j = await postForm('/starcloud/getmodellist-data', {
      fid: o.fid,
      page: String(o.page || 1),
      pagesize: '',
      xn: String(o.xn),
      xq: String(o.xq),
      type: String(o.type == null ? 2 : o.type),
      ut: 's',
      djz: String(o.week),
      role: String(o.role == null ? 3 : o.role),
      mycoursetype: String(o.mycoursetype == null ? 0 : o.mycoursetype),
      loginname: o.loginname,
      loginnameenc: o.loginnameenc,
    });
    if (!j || j.status !== true) throw new Error('getmodellist-data failed: ' + JSON.stringify(j).slice(0, 200));
    return { list: (j.data && j.data.list) || [], pageInfo: (j.data && j.data.pageInfo) || {} };
  }

  async function fetchWeeks(o) {
    const weeks = o.weeks || Array.from({ length: 20 }, (_, i) => i + 1);
    const out = [];
    for (const week of weeks) {
      let list = [];
      let page = 1;
      let totalPage = 1;
      do {
        const r = await fetchWeekPage(Object.assign({}, o, { week, page }));
        list = list.concat(r.list);
        totalPage = Number(r.pageInfo.totalPage) || 1;
        page += 1;
      } while (page <= totalPage);
      out.push({ week, count: list.length, list });
    }
    return out;
  }

  /* 一门课的全部上课记录（含未开始），自动翻页；返回 data.arry 拼接后的数组 */
  async function fetchCourseRecords(c) {
    let arry = [];
    let page = 1;
    let totalPage = 1;
    let totalResult = null;
    do {
      const j = await postForm('/starcloud/getclassrecord', {
        djz: '',
        page: String(page),
        status: '',
        xn: String(c.xn),
        xq: String(c.xq),
        fid: String(c.fid),
        jsgh: c.jsgh,
        kcbh: c.kcbh,
        enc: c.enc,
        id: String(c.id),
      });
      if (!j || j.status !== true) throw new Error('getclassrecord failed: ' + JSON.stringify(j).slice(0, 200));
      const a = (j.data && j.data.arry) || [];
      arry = arry.concat(a);
      const pi = (j.data && j.data.pageInfo) || {};
      totalPage = Number(pi.totalPage) || 1;
      if (pi.totalResult != null) totalResult = Number(pi.totalResult);
      page += 1;
    } while (page <= totalPage);
    if (totalResult != null && totalResult !== arry.length) {
      console.warn(`[chaoxing] 记录数不一致: pageInfo.totalResult=${totalResult}, 实际拿到 ${arry.length}`);
    }
    return arry;
  }

  /* 从页面隐藏 input 读取当前登录会话参数（字段缺失时回退为空字符串） */
  function readPageParams() {
    const v = (id) => (document.getElementById(id) && document.getElementById(id).value) || '';
    return {
      fid: v('fid'), xn: v('xn'), xq: v('xq'),
      loginname: v('loginname'), loginnameenc: v('loginnameenc'),
      type: 2, role: 3, mycoursetype: 0,
    };
  }

  /* 语音字幕（需在 psp-zelda.chaoxing.com 的回放页里调用）：返回 [{speaker, start, end, text}] */
  async function fetchTranscript(o) {
    const u = new URL('/vri-zelda/api/get-transcript', location.origin);
    u.searchParams.set('speechid', String(o.speechid));
    u.searchParams.set('enc', String(o.enc));
    u.searchParams.set('type', o.type == null ? '' : String(o.type));
    return getJson(u.toString());
  }

  /* 课程级长摘要（实测内容偏泛泛，按需用）：回放页 / 详情页里出现过的 starcloud 接口 */
  async function fetchLongSummary(o) {
    const u = new URL('/starcloud/api/get-long-summary', 'https://fanyalubodata.fanya.chaoxing.com');
    u.searchParams.set('speechid', String(o.speechid));
    u.searchParams.set('enc', String(o.enc));
    u.searchParams.set('lessonid', String(o.lessonid));
    return getJson(u.toString());
  }

  /* 把对象存成 JSON 文件（浏览器会弹下载） */
  function saveJson(filename, data) {
    const blob = new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }

  window.chaoxing = { postForm, getJson, readPageParams, fetchWeekPage, fetchWeeks, fetchCourseRecords, fetchTranscript, fetchLongSummary, saveJson };
  console.log('[chaoxing] ready:', Object.keys(window.chaoxing).join(', '));
  return window.chaoxing;
})();
