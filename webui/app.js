/* 交大抢课台 - frontend controller */
let S = null;
let activeTab = 'overview';
let formsInit = false;
let planResp = null;
let filterResp = null;
let catState = { q: '', type: '', campus: '', page: 1, pageSize: 50 };
let catTotal = 0;
let wasFetching = false;
let wasCapfetching = false;
let wasHuoshuiRunning = false;
let filterShown = [];
let filterItems = [];
let planPreview = 0;
let pickedBusy = false;
let pickedPending = null;
let planPage = 0;
let planPickedSig = null;
let planBusy = false;
let alertSeen = new Set();
let alertInit = false;
let loginCodeState = { uuid: '', salt: '' };
let filterPage = 1;
let cookieDirty = false;
let catItems = [];
let catSeq = 0;
let filterSeq = 0;
let tourIndex = 0;
let tourShown = false;
const PLAN_PAGE_SIZE = 20;
const FILTER_PAGE_SIZE = 50;
const TOUR_KEY = 'swjtu_auto_class_tour_v1';
const TOUR_STEPS = [
  {
    tab: 'overview', label: '总览', title: '01 总览 · 先看全局',
    subtitle: '这里汇总全校教学班、可选课程和你的已报课程。登录后会自动生成「我的课表」，并显示当前身份与选课阶段。',
    bullets: [
      '看四张统计卡片：全校教学班、智能筛选可选、已申请、已选上',
      '在「当前身份」「选课窗口」确认登录状态和选课阶段',
      '在「我的课表」按周查看已报课程',
      '用「拉取全校课表」「刷新名额」更新数据，刷新名额约需 30 秒'
    ],
    action: '点「验证登录态」检查登录；尚未登录时，按提示到「07 设置」完成登录，再回来点「刷新名额」。'
  },
  {
    tab: 'catalog', label: '全校课表', title: '02 全校课表 · 查课和老师',
    subtitle: '浏览当前学期的全部教学班，支持按课程名、教师、课号或教学班搜索。内置离线快照，首次打开就能查；登录后可拉取最新课表。',
    bullets: [
      '搜索课程名、教师、课号或教学班，按课程类型、校区过滤',
      '查看课程代码、学分、时间地点和剩余 / 总容量',
      '教师列显示「活水」评分，点「刷新活水评分」可更新',
      '每行可直接点「＋ 加入队列」或「关注余量」'
    ],
    action: '在搜索框输入课程名或课程代码，点「搜索」；想拿最新全校数据时点「重新拉取全校课表」。'
  },
  {
    tab: 'filter', label: '智能筛选', title: '03 智能筛选 · 挑出不冲突的课',
    subtitle: '结合你的已选课表，按条件筛出还能选的教学班。默认只看「智能可选」：没有时间冲突、没有同代码已申请 / 已选，且有余量。',
    bullets: [
      '按课程名 / 代码、老师、课程类型、学院、星期和名额筛选',
      '勾选「专业当学期必修课（优选班）」只看培养方案内的课',
      '用「可选 + 冲突（可强选）」查看冲突课，用「已满」「全部课程」扩大范围',
      '勾选要修的教学班，顶部会显示「已勾选 N 门」'
    ],
    action: '选好筛选条件后点「筛选」，勾选目标教学班，再点「去智能排课 →」。'
  },
  {
    tab: 'plan', label: '智能排课', title: '04 智能排课 · 组合不冲突的方案',
    subtitle: '只从你在「智能筛选」勾选的教学班里排课，同一课程代码的多个教学班每套方案只选一个。方案只表示时间不冲突、名额未满，最终以学校系统结果为准。',
    bullets: [
      '查看「① 已勾选的教学班」，可点「← 去智能筛选勾选」调整',
      '点「开始智能排课 →」生成方案，每页 20 套，可翻页查看',
      '用「预览此方案」或「← 上一个方案 / 下一个方案 →」对照课表：实线是已选，虚线是方案',
      '选好方案后点「可抢教学班加入队列」；「清空已选」只清勾选和方案，不影响已提交申请和队列'
    ],
    action: '点「开始智能排课 →」，翻看几套方案后，在目标方案上点「可抢教学班加入队列」。'
  },
  {
    tab: 'queue', label: '抢课队列', title: '05 抢课队列 · 设参数并发请求',
    subtitle: '对队列里启用的教学班发送多线程选课请求。请求返回成功后会重新核对课表，确认选中才标记为「已成功」；是否选上以学校系统为准。',
    bullets: [
      '调整线程数（1–64）、延迟最小 / 最大（ms）、持续秒数（0 表示不限）',
      '按需勾选「忽略时间冲突」「全部成功即停」「抢课前自动取消旧申请」',
      '每门课可单独勾选「参与」，也可点「移除」移出队列，移除不等于取消申请',
      '在「抢课日志」查看每次请求的结果'
    ],
    action: '确认队列和参数后点「▶ 开始抢课」；需要提前结束点「■ 停止」，已提交的申请不会自动撤销。'
  },
  {
    tab: 'watch', label: '余量报警', title: '06 余量报警 · 盯退课名额',
    subtitle: '关注想蹲的教学班。登录后后台每 5 秒检查一次，出现退课名额会生成提醒；有余量时会按抢课队列规则尝试自动选上，同课程代码的旧课会先退掉。',
    bullets: [
      '输入教学班 ID 或课程名，点「添加关注」',
      '在「正在关注」查看余量和申请 / 已选人数，可点「取消关注」',
      '点「开启浏览器通知」接收退课提醒，也可点「立即检查」马上查一次',
      '提醒显示在「退课提醒」，点「全部已读」清除未读数'
    ],
    action: '先在「02 全校课表」或「03 智能筛选」的课程行点「关注余量」，回到本页点「开启浏览器通知」，需要时点「立即检查」。'
  },
  {
    tab: 'settings', label: '设置', title: '07 设置 · 登录并保存偏好',
    subtitle: '用学号、密码和验证码换取登录凭据，或直接粘贴浏览器里的 Cookie。登录凭据只保存在本机，不会上传到第三方。',
    bullets: [
      '在「账号密码登录」点「获取验证码」，填好验证码后点「登录」',
      '也可粘贴 Cookie，点「保存 Cookie 并验证登录」',
      '在「抢课 / 队列默认参数」调整线程、延迟等，点「保存设置」',
      '在「数据快照」查看课表、名额和活水评分的更新时间'
    ],
    action: '首次使用点「获取验证码」，输入图中字符后点「登录」；登录成功后回「01 总览」查看「我的课表」。'
  }
];

const $ = (id) => document.getElementById(id);
const esc = (v) => (v === null || v === undefined ? '' : String(v)).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const PERIOD_TIMES = ['08:00-08:45', '08:50-09:35', '09:50-10:35', '10:40-11:25', '11:30-12:15',
  '14:00-14:45', '14:50-15:35', '15:40-16:25', '16:40-17:25', '17:30-18:15',
  '19:30-20:15', '20:20-21:05', '21:10-21:55'];
const courseKey = (c) => String((c && (c.courseCode || c.courseName)) || '');

function teacherHtml(c) {
  const name = esc((c && c.staffName) || '');
  const score = c && c.huoshuiScore;
  if (score === null || score === undefined || score === '' || isNaN(Number(score))) return name;
  return name + ' <span class="hs-score" title="活水老师评分 ' + Number(score).toFixed(2) + ' · ' + esc(c.huoshuiReviews || 0) + ' 条评价">活水 ' + Number(score).toFixed(1) + '</span>';
}

function toast(msg, bad = false) {
  const el = $('toast');
  el.textContent = msg;
  el.className = 'toast on' + (bad ? ' bad' : '');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => { el.className = 'toast'; }, 3200);
}

async function getJSON(url) {
  const res = await fetch(url, { cache: 'no-store' });
  const j = await res.json();
  if (!res.ok || j.ok === false) throw new Error(j.error || ('HTTP ' + res.status));
  return j;
}

async function postJSON(url, body = {}) {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await res.json().catch(() => ({ ok: false, error: 'HTTP ' + res.status }));
  if (!res.ok || j.ok === false) throw new Error(j.error || j.message || ('HTTP ' + res.status));
  return j;
}

function pct(a, b) { return b ? Math.round(a / b * 100) : 0; }

/* ------------------------- state ------------------------- */

async function refreshState() {
  try {
    S = await getJSON('/api/state');
    syncPickedToPlan();
    renderState();
    maybeShowTour();
  } catch (e) {
    console.error(e);
  }
}

function syncPickedToPlan() {
  const picked = (S && S.picked) || [];
  const sig = picked.map(x => String(x.teachId)).sort().join(',');
  if (planPickedSig !== sig) {
    planPickedSig = sig; planPage = 0; planPreview = 0; planResp = null;
    if ($('planResult')) renderPlanResult();
  }
}

function fillForms() {
  if (!S) return;
  const st = S.settings;
  $('qThreads').value = st.threads; $('qDelayMin').value = st.delay_min_ms; $('qDelayMax').value = st.delay_max_ms;
  $('qDuration').value = st.duration_sec; $('qIgnore').checked = !!st.ignore_time_conflict; $('qStopAll').checked = !!st.stop_on_all_success;
  $('qAutoCancel').checked = st.auto_cancel !== false;
  $('setThreads').value = st.threads; $('setDelayMin').value = st.delay_min_ms; $('setDelayMax').value = st.delay_max_ms;
  $('setDuration').value = st.duration_sec; $('setIgnore').checked = !!st.ignore_time_conflict; $('setStopAll').checked = !!st.stop_on_all_success;
  $('setAutoCancel').checked = st.auto_cancel !== false;
  $('setCookie').value = st.cookie || '';
  cookieDirty = false;
}

function renderState() {
  if (!S) return;
  const lg = S.login || {}, c = S.counts || {};
  $('chipLogin').textContent = lg.verified ? ('● ' + lg.student.studentName + ' · ' + lg.student.studentId) : '未验证';
  $('chipLogin').className = 'chip ' + (lg.verified ? 'chip-ok' : 'chip-warn');
  $('chipTerm').textContent = (lg.term && lg.term.termName) || (S.catalogMeta && S.catalogMeta.termName) || '—';

  $('statCatalog').textContent = c.catalog ?? '—';
  $('statCatalogSub').textContent = S.fetch.running ? ('拉取中 ' + S.fetch.done + '/' + S.fetch.total) : ((S.catalogMeta.source === 'offline' ? '离线快照 ' : '快照 ') + (S.catalogMeta.fetchedAt || '—'));
  $('statEligible').textContent = (c.filter && c.filter.eligible) ?? '—';
  $('statEligibleSub').textContent = c.filter ? ('剔除 ' + c.filter.conflict + ' 冲突 · ' + c.filter.full + ' 满员') : '—';
  $('statApplied').textContent = c.applied ?? '—';
  $('statAppliedSub').textContent = lg.student ? (lg.student.currentApplyNum + ' 学分 · 上限 ' + lg.student.chooseMax) : '—';
  $('statSelected').textContent = c.selected ?? '—';
  $('statSelectedSub').textContent = lg.student ? ('已选学分 ' + lg.student.chooseNum) : '—';
  $('ovFlowCatalog').textContent = (c.catalog || 0) + ' 班';
  $('ovFlowEligible').textContent = ((c.filter && c.filter.eligible) || 0) + ' 门';
  $('ovFlowGrab').textContent = '队列 ' + (S.queue || []).length + ' 门';

  // identity + window
  $('identityTag').textContent = lg.verified ? '已验证' : '未验证';
  if (lg.verified) {
    const st = lg.student;
    $('identityBody').innerHTML = '<div class="id-name">' + esc(st.studentName) + ' <span class="badge green">已登录</span></div>' +
      '<div class="id-meta">学号 ' + esc(st.studentId) + ' · ' + esc(st.collegeName) + ' · ' + esc(st.majorName) + ' · ' + esc(st.grade) + '</div>' +
      '<div class="id-line"><span class="id-stat">班级 <b>' + esc(st.className) + '</b></span><span class="id-stat">学分上限 <b>' + esc(st.chooseMax) + '</b></span><span class="id-stat">已申请 <b>' + esc(st.currentApplyNum) + '</b> 学分</span><span class="id-stat">已选 <b>' + esc(st.chooseNum) + '</b> 学分</span></div>';
    const t = lg.term || {};
    const phase = lg.phaseText || (lg.chooseTime === true ? '正在选课' : '选课未开始');
    const phaseOk = lg.phase === 'open' || lg.chooseTime === true;
    $('windowBody').innerHTML = '<div class="id-name" style="font-size:20px">' + esc(t.termName || '—') + '</div>' +
      '<div class="id-meta">' + esc(t.courseModeText || '') + ' · 学期 ID ' + esc(t.termId) + '</div>' +
      '<div class="id-line">选课状态：<span class="badge ' + (phaseOk ? 'green' : 'amber') + '">' + esc(phase) + '</span></div>' +
      '<div class="id-line">选课开始：' + esc(t.courseBeginTime) + '<br>选课结束：' + esc(t.courseEndTime) + '</div>' +
      '<div class="id-line">当前选课窗口：' + (lg.chooseTime === true ? '开放中' : '未开放') + '</div>';
  } else {
    $('identityBody').innerHTML = '<p class="muted">点击「验证登录态」，用设置里的 Cookie 登录教务系统。</p>';
    $('windowBody').innerHTML = '<p class="muted">验证后显示当前学期与选课时间窗口。</p>';
  }
  renderTimetable();
  renderQueueState();
  renderDataInfo();
  renderWatch();
  renderPlanPicked();
  if (activeTab === 'plan') renderPlanTimetable();

  if (!formsInit) { fillForms(); formsInit = true; }
  if (!cookieDirty) {
    const cookieValue = S.settings.cookie || '';
    if ($('setCookie').value !== cookieValue) $('setCookie').value = cookieValue;
  }
  if (wasFetching && !S.fetch.running && S.fetch.ok === true) {
    toast('全校课表拉取完成：' + S.fetch.total + ' 个教学班');
    loadCatalog(catState.page || 1);
    if (filterResp) loadFilter();
  }
  if (wasCapfetching && !S.capfetch.running && S.capfetch.ok === true) {
    toast('名额刷新完成');
    loadCatalog(catState.page || 1);
    if (filterResp) loadFilter();
  }
  wasFetching = !!(S.fetch && S.fetch.running);
  wasCapfetching = !!(S.capfetch && S.capfetch.running);
  const hs = S.huoshui || {};
  if ($('huoshuiMeta')) $('huoshuiMeta').textContent = hs.fetchedAt
    ? ('活水评分 ' + hs.teacherCount + ' 位老师 · ' + hs.fetchedAt)
    : '尚未接入活水评分';
  if ($('huoshuiFetchBtn')) {
    $('huoshuiFetchBtn').disabled = !!hs.running;
    $('huoshuiFetchBtn').textContent = hs.running ? '正在刷新活水…' : '刷新活水评分';
  }
  if (wasHuoshuiRunning && !hs.running) {
    if (hs.ok) {
      toast('活水评分已更新：' + hs.teacherCount + ' 位老师有评分');
      loadCatalog(catState.page || 1);
      if (filterResp) loadFilter();
    } else toast('活水评分刷新失败：' + (hs.message || '未知错误'), true);
  }
  wasHuoshuiRunning = !!hs.running;
}

function weekDateRange() {
  const base = new Date(String((S && S.now) || '').replace(' ', 'T'));
  const d = isNaN(base.getTime()) ? new Date() : base;
  const mon = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  mon.setDate(mon.getDate() - ((mon.getDay() + 6) % 7));
  const names = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日'];
  return names.map((name, i) => {
    const x = new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() + i);
    return { name, date: x.getFullYear() + '-' + String(x.getMonth() + 1).padStart(2, '0') + '-' + String(x.getDate()).padStart(2, '0') };
  });
}

function schBlockHTML(b, dash) {
  const title = [b.teachId, b.courseName, b.staffName, b.room, b.text].filter(Boolean).join(' · ');
  return '<div class="sch-block' + (dash ? ' dashed' : '') + '" title="' + esc(title) + '"><b>' +
    (b.teachId ? esc(b.teachId) + ' ' : '') + esc(b.courseName) +
    (b.staffName ? '（' + teacherHtml(b) + '）' : '') + '</b><span>地点: ' + esc(b.room || '—') + '</span></div>';
}

function weekOverlap(a, b) {
  if (!Array.isArray(a) || !Array.isArray(b) || !a.length || !b.length) return true;
  const set = new Set(a.map(Number));
  return b.some(w => set.has(Number(w)));
}

function timetableHTML(blocks, dashedBlocks) {
  const dashes = dashedBlocks || [];
  const visible = (blocks || []).filter(b => !dashes.some(d => +d.day === +b.day && Math.max(+d.start, +b.start) <= Math.min(+d.end, +b.end) && weekOverlap(d.weeks, b.weeks)));
  const all = visible.map(b => ({ b, dash: false })).concat(dashes.map(b => ({ b, dash: true })));
  const seg = {};
  for (let d = 1; d <= 7; d++) {
    const day = all.filter(x => +x.b.day === d).map(x => {
      const s = Math.max(1, +x.b.start || 1), e = Math.min(13, +x.b.end || s);
      return { b: x.b, dash: x.dash, s: s, e: e };
    }).filter(x => x.e >= x.s);
    let p = 1;
    while (p <= 13) {
      const cur = day.filter(x => x.s <= p && x.e >= p);
      let q = p;
      while (q < 13) {
        const nxt = day.filter(x => x.s <= q + 1 && x.e >= q + 1);
        if (nxt.length !== cur.length || (cur.length && !cur.every(x => nxt.includes(x)))) break;
        q++;
      }
      if (cur.length) seg[d + '_' + p] = { span: q - p + 1, html: cur.map(x => schBlockHTML(x.b, x.dash)).join('') };
      p = q + 1;
    }
  }
  const ds = weekDateRange();
  let h = '<div class="sch-scroll"><table class="sch-table"><thead><tr><th class="sch-corner">节<br><small>时间</small></th>' +
    ds.map(x => '<th class="sch-head"><span>' + esc(x.name) + '</span><small>' + esc(x.date) + '</small></th>').join('') + '</tr></thead><tbody>';
  for (let p = 1; p <= 13; p++) {
    h += '<tr><th class="sch-period"><b>' + p + '</b><small>' + PERIOD_TIMES[p - 1] + '</small></th>';
    for (let d = 1; d <= 7; d++) {
      const k = d + '_' + p;
      if (seg[k]) {
        h += '<td class="sch-cell has" rowspan="' + seg[k].span + '">' + seg[k].html + '</td>';
      } else {
        let covered = false;
        for (let q = 1; q < p; q++) { const t = seg[d + '_' + q]; if (t && q + t.span > p) { covered = true; break; } }
        if (!covered) h += '<td class="sch-cell"></td>';
      }
    }
    h += '</tr>';
  }
  return h + '</tbody></table></div>';
}

function renderTimetable() {
  const blocks = (S && S.timetable) || [];
  const courses = (S && S.timetableCourses) || [];
  const sig = JSON.stringify([blocks, courses, S && S.myMeta]);
  if (renderTimetable._sig === sig) return;
  renderTimetable._sig = sig;
  const el = $('timetableGrid');
  const who = (S && S.myMeta && S.myMeta.studentName) || '';
  $('timetableCount').textContent = courses.length + ' 门已报上 · ' + blocks.length + ' 个时间块';
  if ($('timetableMeta')) {
    $('timetableMeta').textContent = courses.length
      ? '按登录用户 ' + who + ' 检索到 ' + courses.length + ' 门已报上的课' + (S.myMeta.fetchedAt ? ' · ' + S.myMeta.fetchedAt : '')
      : (who ? '当前用户 ' + who + ' 暂未检索到已报课程' : '登录后自动检索当前用户已报课程');
  }
  let html = blocks.length ? timetableHTML(blocks, []) : '<div class="empty">还没有已申请 / 已选的课程。</div>';
  if (courses.length) {
    html += '<div class="my-course-list"><div class="muted small" style="margin:10px 0 4px">已报上的课程（含时间待定的课程）</div>' +
      courses.map(c => '<div class="my-course-row"><b>' + esc(c.teachId) + '</b> ' + esc(c.courseName || '') +
        (c.staffName ? ' · ' + teacherHtml(c) : '') + ' · <span class="muted small">' +
        esc(c.classTimePlace || '时间待定').replace(/\n/g, '<br>') + '</span></div>').join('') + '</div>';
  }
  el.innerHTML = html;
}

function renderDataInfo() {
  const c = S.counts || {};
  $('setDataInfo').innerHTML = '<div class="stat-line">' +
    '<div><b>' + (c.catalog || 0) + '</b>全校教学班</div>' +
    '<div><b>' + (c.capacity || 0) + '</b>容量已查</div>' +
    '<div><b>' + (c.preferred || 0) + '</b>推荐/申请列表</div>' +
    '<div><b>' + esc(S.catalogMeta.fetchedAt || '—') + '</b>' + (S.catalogMeta.source === 'offline' ? '离线课表快照' : '课表快照时间') + '</div>' +
    '<div><b>' + esc(S.capacityMeta.fetchedAt || '—') + '</b>容量快照时间</div>' +
    '<div><b>' + esc((S.huoshui || {}).teacherCount || 0) + '</b>活水评分老师</div></div>';
  $('setWindowHint').textContent = (S.login && S.login.phaseText) ? S.login.phaseText : '—';
}

function renderWatch() {
  if (!S) return;
  const watch = S.watch || [], alerts = S.alerts || [], ws = S.watchState || {};
  $('watchCount').textContent = watch.length + ' 个教学班';
  $('watchHint').textContent = '每 5 秒检查一次，有余量会自动按抢课队列规则选上（同课程代码的已选课会先退掉） · ' +
    (ws.checking ? '正在检查…' : ws.lastError ? ws.lastError : ws.lastCheck ? ('上次检查 ' + ws.lastCheck) : '尚未检查') +
    (ws.lastResult ? ' · ' + ws.lastResult : '') +
    (watch.length ? '' : ' · 添加关注后，登录状态下会自动检查');
  $('watchBody').innerHTML = watch.map(w => '<tr>' +
    '<td><span class="tid">' + esc(w.teachId) + '</span><br><span class="muted small">' + esc(w.courseCode || '') + '</span></td>' +
    '<td><div class="cname">' + esc(w.courseName || '') + '</div></td>' +
    '<td>' + teacherHtml(w) + '</td>' +
    '<td class="ctime">' + esc(w.classTimePlace || '') + '</td>' +
    '<td class="num"><b>' + esc(w.remaining === null || w.remaining === undefined ? '—' : w.remaining) + '</b>' + (w.isFull ? '<div class="muted small">已满</div>' : '') + '</td>' +
    '<td class="num">' + esc(w.applyNumber === null || w.applyNumber === undefined ? '—' : w.applyNumber) + ' / ' + esc(w.studentNumber === null || w.studentNumber === undefined ? '—' : w.studentNumber) + '</td>' +
    '<td><button class="btn btn-sm" data-watch-remove="' + esc(w.teachId) + '">取消关注</button></td>' +
    '</tr>').join('');
  $('watchEmpty').style.display = watch.length ? 'none' : '';
  const unread = alerts.filter(a => !a.read).length;
  $('alertCount').textContent = unread ? (unread + ' 条未读') : '0 条未读';
  $('alertList').innerHTML = alerts.length ? alerts.slice(0, 40).map(a => '<div class="alert-item' + (a.read ? '' : ' unread') + '">' +
    '<div><b>' + esc(a.courseName || a.teachId) + '</b> <span class="muted small">' + esc(a.staffName || '') + ' · ' + esc(a.time || '') + '</span>' + (a.read ? '' : ' <span class="badge red">新</span>') + '</div>' +
    '<div>' + esc(a.message || '') + '</div></div>').join('') : '<p class="muted small">暂无提醒。关注的课程出现退课名额后会显示在这里。</p>';
  $('watchBadge').style.display = unread ? '' : 'none';
  $('watchBadge').textContent = unread;
  if (!alertInit) {
    alerts.forEach(a => alertSeen.add(a.id));
    alertInit = true;
  } else {
    for (const a of alerts) {
      if (a.id === undefined || alertSeen.has(a.id)) continue;
      alertSeen.add(a.id);
      toast(a.message || '有课程出现退课名额');
      if (window.Notification && Notification.permission === 'granted') {
        try { new Notification('退课名额提醒', { body: a.message || '' }); } catch (e) {}
      }
    }
  }
}

/* ------------------------- tabs ------------------------- */

function switchTab(name) {
  activeTab = name;
  document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.dataset.tab === name));
  document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.id === 'tab-' + name));
  if (name === 'catalog') loadCatalog(catState.page || 1);
  if (name === 'filter') loadFilter();
  if (name === 'plan') {
    renderPlanPicked();
    if (planResp) renderPlanResult(); else renderPlanTimetable();
  }
}

/* ------------------------- overview buttons ------------------------- */

async function doLogin() {
  if (!S || !S.settings || !String(S.settings.cookie || '').trim()) {
    toast('请先在设置页登录或填写 Cookie', true);
    switchTab('settings');
    return;
  }
  try {
    const j = await postJSON('/api/login', {});
    toast(j.message || '登录验证成功');
    await refreshState();
    await loadCatalog(1);
    await loadFilter();
  } catch (e) { toast('登录失败：' + e.message, true); }
}

async function doFetchCourses() {
  try {
    const j = await postJSON('/api/courses/fetch', {});
    toast(j.message || '正在拉取全校课表…');
    await refreshState();
  } catch (e) { toast('拉取失败：' + e.message, true); }
}

async function doCapacityFetch() {
  try {
    await postJSON('/api/capacity/fetch', {});
    toast('开始刷新名额（约需 30 秒）…');
    await refreshState();
  } catch (e) { toast('刷新失败：' + e.message, true); }
}

async function doHuoshuiFetch() {
  try {
    const j = await postJSON('/api/huoshui/fetch', {});
    toast(j.message || '正在刷新活水评分…');
    await refreshState();
  } catch (e) { toast('刷新活水评分失败：' + e.message, true); }
}

/* ------------------------- catalog ------------------------- */

async function loadCatalog(page) {
  const seq = ++catSeq;
  catState.page = page || 1;
  catState.q = $('catQ').value.trim();
  catState.type = $('catType').value;
  catState.campus = $('catCampus').value;
  const qs = new URLSearchParams({ q: catState.q, courseType: catState.type, campusName: catState.campus, page: catState.page, pageSize: catState.pageSize });
  try {
    const j = await getJSON('/api/catalog?' + qs.toString());
    if (seq !== catSeq) return;
    catTotal = j.total;
    $('catSummary').textContent = '共 ' + j.total + ' 条结果' + (catState.q ? '（关键词：' + catState.q + '）' : '');
    $('catMeta').textContent = S && S.catalogMeta ? (S.catalogMeta.source === 'offline' ? '离线快照 ' : '快照 ') + S.catalogMeta.fetchedAt : '';
    renderCatalog(j.items);
    $('catPageInfo').textContent = '第 ' + catState.page + ' / ' + Math.max(1, Math.ceil(j.total / catState.pageSize)) + ' 页';
    $('catPrev').disabled = catState.page <= 1;
    $('catNext').disabled = catState.page * catState.pageSize >= j.total;
  } catch (e) { if (seq === catSeq) toast('加载课表失败：' + e.message, true); }
}

function capBadge(c) {
  if (c.bucket === 'already' || c.hasApplied || c.hasSelected) {
    if (c.hasSelected) return '<span class="badge green">已选上</span>';
    if (c.hasApplied) return '<span class="badge green">已申请</span>';
    return '<span class="badge gray">同代码已选</span>';
  }
  if (c.conflict) return '<span class="badge red">时间冲突</span>';
  if (c.fullNumber > 0) {
    if (c.remaining === 0) return '<span class="badge amber">已满</span> <span class="muted small">' + c.studentNumber + '/' + c.fullNumber + '</span>';
    return '<span class="num">' + (c.studentNumber || 0) + '/' + c.fullNumber + '</span><div class="muted small">余 ' + c.remaining + '</div>';
  }
  return '<span class="muted small">—</span>';
}

function queueBtn(c) {
  if (c.hasApplied || c.status === '已申请') return '<span class="muted small">已申请</span> <button class="btn btn-sm" data-cancel-apply="' + esc(c.teachId) + '">取消申请</button>';
  if (c.hasSelected || c.status === '已选') return '<span class="muted small">已选</span>';
  const queued = ((S && S.queue) || []).some(x => String(x.teachId) === String(c.teachId));
  if (queued) return '<span class="badge blue">已在队列</span>';
  if (c.codeTaken) return '<button class="btn btn-sm add-queue" data-queue-add="' + esc(c.teachId) + '" title="同课程代码已有选课，抢课时会先退旧课">＋ 换班队列</button>';
  return '<button class="btn btn-sm add-queue" data-queue-add="' + esc(c.teachId) + '">＋ 加入队列</button>';
}

function watchBtn(c) {
  const watched = ((S && S.watch) || []).some(x => String(x.teachId) === String(c.teachId));
  if (watched) return '<span class="muted small">已关注余量</span>';
  return '<button class="btn btn-sm" data-watch-add="' + esc(c.teachId) + '">关注余量</button>';
}

function renderCatalog(items) {
  const body = $('catBody');
  catItems = items || [];
  if (!items || !items.length) { body.innerHTML = '<tr><td colspan="9" class="empty">没有匹配的课程</td></tr>'; return; }
  body.innerHTML = items.map(c => '<tr>' +
    '<td><span class="tid">' + esc(c.teachId) + '</span><br><span class="muted small">' + esc(c.teachClassName || '') + '</span></td>' +
    '<td><div class="cname">' + esc(c.courseName) + '</div></td>' +
    '<td><span class="tid">' + esc(c.courseCode || '') + '</span></td>' +
    '<td>' + teacherHtml(c) + '</td>' +
    '<td class="num">' + esc(c.creditHour) + '</td>' +
    '<td><span class="badge ' + (c.courseType === '必修' ? 'red' : c.courseType === '限选' ? 'blue' : 'gray') + '">' + esc(c.courseType) + '</span></td>' +
    '<td class="ctime">' + (esc(c.classTimePlace) || '<span class="muted">未排时间</span>') + '</td>' +
    '<td>' + capBadge(c) + '</td>' +
    '<td>' + queueBtn(c) + ' ' + watchBtn(c) + '</td>' +
    '</tr>').join('');
}

function buildFacets() {
  if (!S || !S.facets) return;
  const types = $('catType'), campuses = $('catCampus');
  const curT = types.value, curC = campuses.value;
  types.innerHTML = '<option value="">全部类型</option>' + S.facets.types.map(x => '<option value="' + esc(x.name) + '">' + esc(x.name) + ' (' + x.count + ')</option>').join('');
  campuses.innerHTML = '<option value="">全部校区</option>' + S.facets.campuses.map(x => '<option value="' + esc(x.name) + '">' + esc(x.name) + ' (' + x.count + ')</option>').join('');
  types.value = curT; campuses.value = curC;
  if (!$('fType')) return;
  const fType = $('fType'), fCollege = $('fCollege'), curFT = fType.value, curFC = fCollege.value;
  fType.innerHTML = '<option value="">全部类型</option>' + S.facets.types.map(x => '<option value="' + esc(x.name) + '">' + esc(x.name) + ' (' + x.count + ')</option>').join('');
  fCollege.innerHTML = '<option value="">全部学院</option>' + (S.facets.colleges || []).map(x => '<option value="' + esc(x.name) + '">' + esc(x.name) + ' (' + x.count + ')</option>').join('');
  fType.value = curFT; fCollege.value = curFC;
}

/* ------------------------- filter ------------------------- */

async function loadFilter() {
  const seq = ++filterSeq;
  filterPage = 1;
  try {
    filterResp = await getJSON('/api/filter?limit=5000&scope=all');
    if (seq !== filterSeq) return;
    renderFilter();
  } catch (e) { if (seq === filterSeq) toast('筛选失败：' + e.message, true); }
}

function filterQuery() {
  return {
    name: $('fName').value.trim().toLowerCase(), teacher: $('fTeacher').value.trim().toLowerCase(),
    seat: $('fSeat').value, type: $('fType').value, college: $('fCollege').value,
    day: $('fDay').value, required: $('fRequired').checked,
  };
}

function filterPass(c, q) {
  if (q.name && !((c.courseName || '') + ' ' + (c.courseCode || '')).toLowerCase().includes(q.name)) return false;
  if (q.teacher && !(c.staffName || '').toLowerCase().includes(q.teacher)) return false;
  if (q.seat === 'eligible' && c.bucket !== 'eligible') return false;
  if (q.seat === 'open' && c.isFull) return false;
  if (q.seat === 'full' && !c.isFull) return false;
  if (q.seat === 'conflict' && c.bucket !== 'conflict') return false;
  if (q.seat === 'pickable' && c.bucket !== 'eligible' && c.bucket !== 'conflict') return false;
  if (q.seat === 'already' && c.bucket !== 'already') return false;
  if (q.type && c.courseType !== q.type) return false;
  if (q.college && c.collegeName !== q.college) return false;
  if (q.day && !(c.blocks || []).some(b => String(b.day) === q.day)) return false;
  if (q.required && !c.required) return false;
  return true;
}

function filterBadge(c) {
  if (c.bucket === 'eligible') return '<span class="badge green">可选</span>';
  if (c.bucket === 'full') return '<span class="badge amber">已满</span>';
  if (c.bucket === 'conflict') return '<span class="badge red" title="与当前课表冲突，可强行勾选">时间冲突 · 可强选</span>';
  if (c.bucket === 'already') return '<span class="badge gray">' + (c.hasSelected ? '已选' : c.hasApplied ? '已申请' : '同代码已选') + '</span>';
  return '';
}

function shortClassNames(s) {
  const a = String(s || '').split(',').map(x => x.trim()).filter(Boolean);
  return a.length > 3 ? a.slice(0, 3).join('、') + ' 等 ' + a.length + ' 班' : a.join('、');
}

function renderFilter() {
  if (!filterResp) return;
  const s = filterResp.stats;
  $('fEligible').textContent = s.eligible; $('fConflict').textContent = s.conflict;
  $('fFull').textContent = s.full; $('fAlready').textContent = s.already;
  $('fOccupiedCount').textContent = filterResp.occupied.length + ' 门 · ' + filterResp.occupiedSlotCount + ' 个节次';
  $('fOccupied').innerHTML = filterResp.occupied.length ? filterResp.occupied.map(x => '<span class="chip-item" title="' + esc(x.time || '') + '">' + esc(x.courseName) + ' <span class="muted small">' + esc((x.time || '').split('\n')[0]) + '</span></span>').join('') : '<span class="muted small">当前没有已申请课程，无占用。</span>';
  const all = filterResp.items || [];
  const q = filterQuery();
  const items = all.filter(c => filterPass(c, q)).sort((a, b) => ((b.remaining ?? 0) - (a.remaining ?? 0)) || ((b.creditHour || 0) - (a.creditHour || 0)) || String(a.courseName || '').localeCompare(String(b.courseName || ''), 'zh'));
  filterItems = items;
  const totalPages = Math.max(1, Math.ceil(items.length / FILTER_PAGE_SIZE));
  filterPage = Math.min(Math.max(1, filterPage), totalPages);
  const start = (filterPage - 1) * FILTER_PAGE_SIZE;
  const show = items.slice(start, start + FILTER_PAGE_SIZE);
  filterShown = show;
  const pickedSet = new Set(((S && S.picked) || []).map(x => String(x.teachId)));
  $('fPickCount').textContent = '已勾选 ' + pickedSet.size + ' 门';
  $('fSummary').textContent = '匹配 ' + items.length + ' 条 / 共 ' + all.length + ' 条 · 已按余量从多到少排序 · 第 ' + filterPage + ' / ' + totalPages + ' 页';
  $('filterBody').innerHTML = show.length ? show.map(c => '<tr>' +
    '<td><input type="checkbox" class="pick-box" data-filter-pick="' + esc(c.teachId) + '" ' + (pickedSet.has(String(c.teachId)) ? 'checked ' : '') + ' title="' + (c.bucket === 'already' ? '已申请或同课程代码已选，可勾选用于换班排课' : c.bucket === 'conflict' ? '与当前课表冲突，可强行勾选' : c.bucket === 'full' ? '已满员，可勾选并尝试抢课' : '') + '"></td>' +
    '<td><span class="tid">' + esc(c.teachId) + '</span><br><span class="muted small" title="' + esc(c.teachClassName || '') + '">' + esc(shortClassNames(c.teachClassName)) + '</span></td>' +
    '<td><div class="cname">' + esc(c.courseName) + '</div></td>' +
    '<td><span class="tid">' + esc(c.courseCode || '') + '</span></td>' +
    '<td>' + teacherHtml(c) + '</td><td class="num">' + esc(c.creditHour) + '</td>' +
    '<td class="ctime">' + esc(c.classTimePlace) + '</td>' +
    '<td>' + (c.remaining === null ? '—' : c.remaining) + '<span class="muted small"> / ' + esc(c.fullNumber) + '</span></td>' +
    '<td>' + filterBadge(c) + '</td>' +
    '<td>' + queueBtn(c) + ' ' + watchBtn(c) + '</td>' +
    '</tr>').join('') : '<tr><td colspan="10" class="empty">没有符合筛选条件的课程</td></tr>';
  $('fCheckAll').disabled = !show.length;
  $('fCheckAll').checked = show.length > 0 && show.every(c => pickedSet.has(String(c.teachId)));
  $('fCheckAll').indeterminate = show.some(c => pickedSet.has(String(c.teachId))) && !$('fCheckAll').checked;
  $('fCheckAll').title = '全选当前页（' + show.length + ' 条）';
  $('filterPageInfo').textContent = '第 ' + filterPage + ' / ' + totalPages + ' 页 · 第 ' + (items.length ? start + 1 : 0) + '–' + (start + show.length) + ' 条';
  $('filterPrev').disabled = filterPage <= 1;
  $('filterNext').disabled = filterPage >= totalPages;
}

async function setPickedIds(ids) {
  if (pickedBusy) { pickedPending = ids; return; }
  pickedBusy = true;
  document.querySelectorAll('.pick-box, #fCheckAll').forEach(x => { x.disabled = true; });
  try {
    await postJSON('/api/picked', { teachIds: ids });
    await refreshState();
    renderPlanPicked();
  } catch (e) { toast('保存已选课程失败：' + e.message, true); }
  finally {
    pickedBusy = false; if (filterResp) renderFilter();
    if (pickedPending !== null) { const p = pickedPending; pickedPending = null; setPickedIds(p); }
  }
}

function resetFilter() {
  $('fName').value = ''; $('fTeacher').value = ''; $('fSeat').value = 'eligible';
  $('fType').value = ''; $('fCollege').value = ''; $('fDay').value = ''; $('fRequired').checked = false;
  filterPage = 1;
  renderFilter();
}

/* ------------------------- plan ------------------------- */

function renderPlanPicked() {
  const el = $('planPickedList');
  if (!el) return;
  const picked = (S && S.picked) || [];
  const codes = new Set(picked.map(courseKey).filter(Boolean));
  $('planPickedCount').textContent = codes.size + ' 门 · ' + picked.length + ' 个教学班';
  el.innerHTML = picked.length ? picked.map(c => '<span class="chip-item"><b>' + esc(c.courseName) + '</b> ' + teacherHtml(c) +
    ' <span class="muted small">' + esc(c.courseCode || '') + ' · ' + esc(c.teachId || '') + (c.hasApplied ? ' · 已申请' : (c.hasSelected ? ' · 已选' : '')) + '</span></span>').join('') :
    '<span class="muted small">还没有在「智能筛选」勾选课程。先去勾选要修的课。</span>';
  renderPlanChoiceBox();
}

function renderPlanChoiceBox() {
  const el = $('planChoiceBox'); if (!el) return;
  const picked = (S && S.picked) || [];
  const codes = [...new Set(picked.map(courseKey).filter(Boolean))];
  if (!codes.length) { el.innerHTML = '<span class="muted small">先在「智能筛选」勾选需要修的课程。</span>'; return; }
  el.innerHTML = '<div class="choice-title">排课范围：' + codes.length + ' 个课程代码 · ' + picked.length + ' 个已勾选教学班 <span class="muted small">只从你勾选的教学班中组合；同课程代码可勾选多个教师 / 时间，每套方案同一代码只选一个教学班。已申请 / 已选课程占用的时段先腾出，与其它已选课程不冲突且未满员的已勾选教学班都参与组合。</span></div>';
}

function planDashedBlocks() {
  const sol = planResp && planResp.solutions && planResp.solutions[planPreview];
  if (!sol) return [];
  const out = [];
  (sol.items || []).forEach(it => {
    if (it.hasApplied || it.hasSelected) return;
    (it.blocks || []).forEach(b => out.push(Object.assign({}, b, {
      courseName: it.name, staffName: it.staffName, teachId: it.teachId, courseCode: it.courseCode
    })));
  });
  return out;
}

function renderPlanTimetable() {
  const el = $('planTimetable');
  if (!el) return;
  const solid = ((S && S.timetable) || []).slice();
  const sol = planResp && planResp.solutions && planResp.solutions[planPreview];
  const dashes = planDashedBlocks();
  let shown = solid;
  if (sol) {
    const codes = new Set((sol.items || []).map(it => String(it.courseCode || it.name || '')));
    shown = solid.filter(b => !codes.has(String(b.courseCode || b.courseName || '')));
    (sol.items || []).forEach(it => {
      if (!(it.hasApplied || it.hasSelected)) return;
      (it.blocks || []).forEach(b => shown.push(Object.assign({}, b, {
        courseName: it.name, staffName: it.staffName, teachId: it.teachId, courseCode: it.courseCode
      })));
    });
  }
  $('planTtStamp').textContent = sol ? ('预览方案 ' + sol.index + ' · 实线=当前已选/已申请，虚线=方案待换选') : ((solid.length || 0) + ' 个时间块');
  el.innerHTML = (shown.length || dashes.length) ? timetableHTML(shown, dashes) : '<div class="empty">还没有已选课表。先到「智能筛选」勾选课程。</div>';
  const bar = $('planPreviewBar');
  if (planResp && planResp.solutions && planResp.solutions.length) {
    const sols = planResp.solutions;
    const total = Number(planResp.total != null ? planResp.total : sols.length);
    const offset = Number(planResp.offset || 0);
    const hasPrev = planPreview > 0 || offset > 0 || (planPreview < 0 && sols.length > 0);
    const hasNext = (planPreview >= 0 && planPreview + 1 < sols.length) || (planPreview < 0 && sols.length > 0) || offset + sols.length < total;
    bar.innerHTML = '<button class="btn btn-sm" data-plan-step="-1"' + (hasPrev ? '' : ' disabled') + ' title="切换到上一个方案（跨页自动加载）">← 上一个方案</button>' +
      '<button class="btn btn-sm" data-plan-step="1"' + (hasNext ? '' : ' disabled') + ' title="切换到下一个方案（跨页自动加载）">下一个方案 →</button>' +
      '<span class="muted small">本页课表预览：</span>' + sols.map((s, i) => '<button class="btn btn-sm' + (i === planPreview ? ' btn-primary' : '') + '" data-plan-preview="' + i + '">方案 ' + esc(s.index) + '</button>').join('') +
      '<button class="btn btn-sm' + (planPreview === -1 ? ' btn-primary' : '') + '" data-plan-preview="-1">只看已选</button>';
  } else bar.innerHTML = '<span class="muted small">运行「开始智能排课」后，这里可以切换查看当前页每套方案的虚线课表。</span>';
}

async function runPlan(offset = 0) {
  if (planBusy) return;
  const picked = (S && S.picked) || [];
  const need = [...new Set(picked.map(courseKey).filter(Boolean))];
  if (!need.length) { toast('先到「智能筛选」勾选需要修的课', true); return; }
  planBusy = true;
  try {
    $('planRunBtn').disabled = true; $('planRunBtn').textContent = '正在排课…';
    const r = await postJSON('/api/plan', { requirements: need, pageSize: PLAN_PAGE_SIZE, offset: Math.max(0, offset | 0) });
    planResp = r; planPage = r.offset || 0; planPreview = 0;
    renderPlanResult();
    await refreshState();
  } catch (e) { toast('排课失败：' + e.message, true); }
  finally { planBusy = false; $('planRunBtn').disabled = false; $('planRunBtn').textContent = '开始智能排课 →'; }
}

async function loadPlanPage(offset, previewIndex = 0) {
  if (!planResp || planBusy) return;
  if (offset < 0 || offset >= (planResp.total || 0)) return;
  planBusy = true;
  try {
    const r = await postJSON('/api/plan', { requirements: planResp.requirementCodes || [], pageSize: planResp.limit || PLAN_PAGE_SIZE, offset });
    planResp = r; planPage = r.offset || 0;
    const n = (r.solutions || []).length;
    planPreview = n ? (previewIndex < 0 ? n - 1 : Math.min(Math.max(0, previewIndex), n - 1)) : 0;
    renderPlanResult();
    const el = $('planResult'); if (el && el.scrollIntoView) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (e) { toast('翻页失败：' + e.message, true); }
  finally { planBusy = false; }
}

async function stepPlanPreview(dir) {
  const sols = (planResp && planResp.solutions) || [];
  if (!sols.length || planBusy) return;
  const next = planPreview < 0 ? (dir > 0 ? 0 : sols.length - 1) : planPreview + dir;
  if (next >= 0 && next < sols.length) { planPreview = next; renderPlanResult(); return; }
  const total = Number(planResp.total || 0), step = planResp.limit || PLAN_PAGE_SIZE, offset = Number(planResp.offset || 0);
  if (dir > 0 && offset + sols.length < total) await loadPlanPage(offset + step, 0);
  else if (dir < 0 && offset > 0) await loadPlanPage(Math.max(0, offset - step), -1);
}

function renderPlanResult() {
  const el = $('planResult');
  if (!el) return;
  if (!planResp) { el.innerHTML = ''; return; }
  const r = planResp;
  const sols = r.solutions || [];
  const total = Number(r.total != null ? r.total : sols.length);
  const step = r.limit || PLAN_PAGE_SIZE;
  const offset = Number(r.offset || 0);
  const cc = r.candidateCodeCounts || {};
  const candTotal = Object.keys(cc).reduce((a, k) => a + (Number(cc[k]) || 0), 0);
  let h = '';
  if (r.unresolved && r.unresolved.length) h += '<div class="unresolved">⚠ 没有可用教学班（无候选项 / 全冲突 / 全满）：' + r.unresolved.map(esc).join('、') + '</div>';
  if (r.requirementCodes && r.requirementCodes.length) {
    h += '<div class="card" style="padding:10px 14px;margin:8px 0"><div class="small"><b>候选范围：</b>' + r.requirementCodes.length + ' 个课程代码 · ' + candTotal + ' 个已勾选教学班（仅来自已勾选；已剔除满员及与其它已选课程冲突的教学班）</div>' +
      '<div style="margin-top:6px">' + r.requirementCodes.map(code => '<span class="chip-item">' + esc(code) + ' <span class="muted small">' + (Number(cc[code]) || 0) + ' 个班</span></span>').join(' ') + '</div></div>';
  }
  if (!total || !sols.length) {
    el.innerHTML = h + '<div class="card"><p class="muted">' + esc(r.message || '没有找到可行方案') + '</p></div>';
    renderPlanTimetable();
    return;
  }
  const start = offset + 1, end = offset + sols.length;
  const pageNo = Math.floor(offset / step) + 1;
  const totalPages = Math.max(1, Math.ceil(total / step));
  const pager = '<div class="plan-pager">' +
    '<button class="btn btn-sm" data-plan-page="' + Math.max(0, offset - step) + '"' + (offset <= 0 ? ' disabled' : '') + '>← 上一页</button>' +
    '<span class="muted small">第 ' + pageNo + ' / ' + totalPages + ' 页 · 第 ' + start + '–' + end + ' 套 / 共 ' + total.toLocaleString('zh-CN') + ' 套</span>' +
    '<button class="btn btn-sm" data-plan-page="' + (offset + step) + '"' + (end >= total ? ' disabled' : '') + '>下一页 →</button></div>';
  h += '<div class="page-head" style="margin:18px 0 10px"><div><h3 style="font-size:20px">排课结果 · 共 ' + total.toLocaleString('zh-CN') + ' 套可行方案</h3>' +
    '<p class="muted small">从已勾选教学班中枚举所有与其它已选课程不冲突且未满员的组合；同课程代码可勾选多个教师 / 时间，每套方案同一代码只选一个教学班。每页 ' + step + ' 套，可翻页查看全部。点「可抢教学班加入队列」会把本方案中尚未在当前课表的班加入抢课队列。</p></div></div>' + pager;
  sols.forEach((sol, i) => {
    const fresh = (sol.items || []).filter(x => !(x.hasApplied || x.hasSelected));
    h += '<div class="card plan-card"><div class="plan-head"><div><span class="plan-no">方案 ' + sol.index + '</span><span class="plan-credit">' + sol.items.length + ' 门课 · 共 ' + sol.totalCredit + ' 学分</span></div>' +
      '<div class="row-actions"><button class="btn btn-sm' + (i === planPreview ? ' btn-primary' : '') + '" data-plan-preview="' + i + '">预览此方案</button>' +
      (fresh.length ? '<button class="btn btn-primary btn-sm" data-plan-queue="' + i + '">可抢教学班加入队列</button>' : '<span class="badge green">全部已在当前课表</span>') + '</div></div>' +
      '<table class="data-table"><thead><tr><th>课程 / 课程代码</th><th>教学班</th><th>教师</th><th>学分</th><th>时间 · 地点</th></tr></thead><tbody>' +
      sol.items.map(it => '<tr><td class="cname">' + esc(it.name) + '<br><span class="muted small">' + esc(it.courseCode || '') + '</span></td><td class="tid">' + esc(it.teachId) + '<br><span class="muted small">' + esc(it.teachClassName || '') + '</span></td><td>' + teacherHtml(it) + (it.hasApplied || it.hasSelected ? ' <span class="badge green">当前</span>' : '') + '</td><td class="num">' + esc(it.creditHour) + '</td><td class="ctime">' + esc(it.classTimePlace) + '</td></tr>').join('') +
      '</tbody></table></div>';
  });
  h += pager;
  el.innerHTML = h;
  renderPlanTimetable();
}

/* ------------------------- queue ------------------------- */

function stateName(st) { return ({ pending: '待抢', running: '请求中', success: '已成功', need_confirm: '需确认', replaced: '已退课让位' }[st] || st || '待抢'); }
function stateClass(st) { return ({ success: 'green', running: 'blue', need_confirm: 'amber', pending: 'gray' }[st] || 'gray'); }

function renderQueueState() {
  if (!S) return;
  const g = S.grab || {};
  const st = g.stats || {};
  const busy = !!g.running;
  $('gStatus').textContent = busy ? '运行中' : (g.startedAt ? '已停止' : '待命');
  $('gElapsed').textContent = g.startedAt ? ('已过 ' + (g.elapsed || 0) + ' 秒' + (g.stopReason ? ' · ' + g.stopReason : '')) : '—';
  $('gAttempts').textContent = st.attempts || 0;
  $('gRate').textContent = (st.rate || 0) + ' 次/秒';
  $('gSuccess').textContent = st.success || 0;
  $('gErrors').textContent = st.errors || 0;
  $('gConfigHint').textContent = '当前配置：' + ((g.config && g.config.threads) || (S.settings.threads)) + ' 线程 · 延迟 ' + ((g.config && g.config.delayMinMs) || S.settings.delay_min_ms) + '–' + ((g.config && g.config.delayMaxMs) || S.settings.delay_max_ms) + ' ms';
  $('grabStartBtn').disabled = busy;
  $('grabStopBtn').disabled = !busy;

  const q = S.queue || [];
  $('queueCount').textContent = q.filter(x => x.enabled !== false && !x.success).length;
  $('queueEmpty').style.display = q.length ? 'none' : 'block';
  const qhtml = q.map(x => '<tr>' +
    '<td><input type="checkbox" data-queue-toggle="' + esc(x.teachId) + '" ' + (x.enabled !== false ? 'checked' : '') + '></td>' +
    '<td class="tid">' + esc(x.teachId) + '</td><td class="cname">' + esc(x.courseName) + '</td>' +
    '<td>' + esc(x.staffName || '') + '</td><td class="ctime">' + esc(x.classTimePlace || '') + '</td>' +
    '<td><span class="badge ' + stateClass(x.state) + '">' + stateName(x.state) + '</span></td>' +
    '<td class="num">' + (x.attempts || 0) + '</td><td class="small clickable">' + esc(x.lastMessage || '') + '</td>' +
    '<td>' + (x.success ? '<button class="btn btn-sm" data-cancel-apply="' + esc(x.teachId) + '">取消申请</button> ' : '') + '<button class="btn btn-sm" data-queue-remove="' + esc(x.teachId) + '">移除</button></td></tr>').join('');
  if (renderQueueState._qhtml !== qhtml) { $('queueBody').innerHTML = qhtml; renderQueueState._qhtml = qhtml; }
  const logs = (g.logs || []).slice(-200);
  $('logCount').textContent = logs.length + ' 条';
  if (logs.length) {
    const box = $('grabLog');
    const stick = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
    const oldTop = box.scrollTop;
    box.innerHTML = logs.map(L => '<div class="log-line ' + (L.ok ? 'ok' : (L.kind === 'error' || L.kind === 'rate_limit' ? 'bad' : '')) + '">' +
      '<span class="lt">' + esc(L.time) + '</span> <span class="thread">[' + esc(L.thread) + ']</span> ' + esc(L.teachId) + ' ' + esc(L.message || '') +
      (L.ms ? ' <span class="lt">(' + L.ms + 'ms)</span>' : '') + '</div>').join('');
    box.scrollTop = stick ? box.scrollHeight : oldTop;
  }
}

function refreshTableViews() {
  if (activeTab === 'catalog') renderCatalog(catItems);
  if (filterResp) renderFilter();
}

async function addQueue(ids) {
  if (!ids || !ids.length) return;
  try {
    const j = await postJSON('/api/queue_add', { teachIds: ids });
    toast(j.added > 0 ? ('已加入抢课队列 ' + j.added + ' 门') : '这些课程已在队列中');
    await refreshState();
    refreshTableViews();
  } catch (e) { toast('加入队列失败：' + e.message, true); }
}

async function startGrab() {
  const body = { threads: +$('qThreads').value || 1, delay_min_ms: +$('qDelayMin').value || 0,
    delay_max_ms: +$('qDelayMax').value || 0, duration_sec: +$('qDuration').value || 0,
    ignore_time_conflict: $('qIgnore').checked, stop_on_all_success: $('qStopAll').checked,
    auto_cancel: $('qAutoCancel').checked };
  try { const j = await postJSON('/api/grab_start', body); toast('抢课已开始'); await refreshState(); }
  catch (e) { toast('启动失败：' + e.message, true); }
}

async function stopGrab() {
  try { await postJSON('/api/grab_stop', {}); toast('已发送停止信号'); await refreshState(); }
  catch (e) { toast(e.message, true); }
}

async function saveSettings() {
  const body = { threads: +$('setThreads').value || 1,
    delay_min_ms: +$('setDelayMin').value || 0, delay_max_ms: +$('setDelayMax').value || 0,
    duration_sec: +$('setDuration').value || 0, ignore_time_conflict: $('setIgnore').checked,
    stop_on_all_success: $('setStopAll').checked, auto_cancel: $('setAutoCancel').checked };
  if (cookieDirty) body.cookie = $('setCookie').value.trim();
  try { await postJSON('/api/settings', body); cookieDirty = false; toast('设置已保存'); await refreshState(); }
  catch (e) { toast('保存失败：' + e.message, true); }
}

async function saveLogin() {
  try {
    await postJSON('/api/settings', { cookie: $('setCookie').value.trim() });
    const j = await postJSON('/api/login', {});
    cookieDirty = false;
    toast(j.message || '验证成功');
    await refreshState();
    await loadCatalog(1);
    await loadFilter();
  } catch (e) { toast('登录失败：' + e.message, true); }
}

async function loadLoginCode() {
  try {
    const j = await postJSON('/api/login_code', {});
    loginCodeState = { uuid: j.uuid || '', salt: j.salt || '' };
    const img = $('loginCaptcha');
    if (j.img) { img.src = j.img; img.style.display = 'block'; }
    $('loginCode').value = '';
    $('loginPwdHint').textContent = '请输入图中验证码';
  } catch (e) { $('loginPwdHint').textContent = '获取失败：' + e.message; toast('获取验证码失败：' + e.message, true); }
}

async function doPasswordLogin() {
  const username = $('loginUser').value.trim(), password = $('loginPass').value, code = $('loginCode').value.trim();
  if (!username || !password || !code) { toast('请填写学号、密码和验证码', true); return; }
  if (!loginCodeState.uuid) { toast('请先点「获取验证码」', true); return; }
  try {
    const j = await postJSON('/api/login_password', { username, password, code, uuid: loginCodeState.uuid, salt: loginCodeState.salt });
    toast(j.message || '登录成功');
    $('loginPass').value = ''; $('loginCode').value = '';
    loginCodeState = { uuid: '', salt: '' };
    cookieDirty = false;
    $('loginCaptcha').style.display = 'none';
    $('loginPwdHint').textContent = '已登录，ytoken 已写入';
    await refreshState();
    if (S && S.settings) $('setCookie').value = S.settings.cookie || '';
    await loadCatalog(1);
    await loadFilter();
  } catch (e) {
    toast('登录失败：' + e.message, true);
    await loadLoginCode();
  }
}

/* ------------------------- first-run guide ------------------------- */

function renderTour() {
  const step = TOUR_STEPS[tourIndex];
  $('tourTitle').textContent = step.title;
  $('tourSubtitle').textContent = step.subtitle;
  $('tourBullets').innerHTML = step.bullets.map(x => '<li>' + esc(x) + '</li>').join('');
  $('tourAction').textContent = step.action;
  $('tourProgress').textContent = (tourIndex + 1) + ' / ' + TOUR_STEPS.length;
  $('tourStepList').innerHTML = TOUR_STEPS.map((s, i) =>
    '<button type="button" class="tour-step' + (i === tourIndex ? ' on' : '') + (i < tourIndex ? ' done' : '') + '" data-tour-step="' + i + '"><b>' + String(i + 1).padStart(2, '0') + '</b><span>' + esc(s.label) + '</span></button>').join('');
  $('tourPrev').disabled = tourIndex === 0;
  $('tourNext').textContent = tourIndex === TOUR_STEPS.length - 1 ? '完成并开始使用' : '下一步';
}

function openTour(index = 0) {
  tourIndex = Math.max(0, Math.min(TOUR_STEPS.length - 1, index));
  renderTour();
  $('tourMask').hidden = false;
  document.body.classList.add('tour-lock');
  $('tourNext').focus();
}

function closeTour() {
  $('tourMask').hidden = true;
  document.body.classList.remove('tour-lock');
  try { localStorage.setItem(TOUR_KEY, '1'); } catch (e) { /* ignore */ }
  if (S && !S.tourSeen) {
    S.tourSeen = true;
    postJSON('/api/tour_seen', {}).catch(() => {});
  }
}

function maybeShowTour() {
  if (!S || S.tourSeen || tourShown) return;
  tourShown = true;
  try {
    if (localStorage.getItem(TOUR_KEY) === '1') return;
  } catch (e) { /* ignore */ }
  openTour(0);
}

async function addWatchQuery(q) {
  q = (q || $('watchQuery').value || '').trim();
  if (!q) { toast('请输入教学班 ID 或课程名', true); return; }
  try {
    const j = await postJSON('/api/watch_add', { query: q });
    toast(j.message || '已添加关注');
    $('watchQuery').value = '';
    await refreshState();
    refreshTableViews();
  } catch (e) { toast('添加关注失败：' + e.message, true); }
}

async function watchCheckNow() {
  try { await postJSON('/api/watch_check', {}); toast('已开始检查关注课程的名额'); await refreshState(); }
  catch (e) { toast('检查失败：' + e.message, true); }
}

function requestWatchNotify() {
  if (!window.Notification) { toast('当前浏览器不支持桌面通知', true); return; }
  const p = Notification.requestPermission();
  if (p && p.then) p.then(r => toast(r === 'granted' ? '浏览器通知已开启' : '未授权浏览器通知', r !== 'granted'));
}

async function cancelApply(tid) {
  if (!confirm('确认取消教学班 ' + tid + ' 的选课申请？')) return;
  try { const j = await postJSON('/api/cancel', { teachId: tid }); toast(j.message || '取消申请成功'); await refreshState(); refreshTableViews(); }
  catch (e) { toast('取消失败：' + e.message, true); }
}

/* ------------------------- init ------------------------- */

function init() {
  document.querySelectorAll('.tab').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.tab)));

  $('ovLoginBtn').addEventListener('click', doLogin);
  $('ovFetchBtn').addEventListener('click', doFetchCourses);
  $('ovCapacityBtn').addEventListener('click', doCapacityFetch);
  $('catFetchBtn').addEventListener('click', doFetchCourses);
  $('huoshuiFetchBtn').addEventListener('click', doHuoshuiFetch);
  $('catSearchBtn').addEventListener('click', () => loadCatalog(1));
  $('catQ').addEventListener('keydown', e => { if (e.key === 'Enter') loadCatalog(1); });
  $('catPrev').addEventListener('click', () => loadCatalog(Math.max(1, catState.page - 1)));
  $('catNext').addEventListener('click', () => loadCatalog(catState.page + 1));
  $('filterRefreshBtn').addEventListener('click', loadFilter);
  $('filterSearchBtn').addEventListener('click', () => { filterPage = 1; renderFilter(); });
  $('filterPrev').addEventListener('click', () => { if (filterPage > 1) { filterPage--; renderFilter(); } });
  $('filterNext').addEventListener('click', () => { filterPage++; renderFilter(); });
  ['fSeat', 'fType', 'fCollege', 'fDay', 'fRequired'].forEach(id => $(id).addEventListener('change', () => { filterPage = 1; renderFilter(); }));
  ['fName', 'fTeacher'].forEach(id => $(id).addEventListener('keydown', e => { if (e.key === 'Enter') { filterPage = 1; renderFilter(); } }));
  $('filterResetBtn').addEventListener('click', resetFilter);
  $('filterToPlanBtn').addEventListener('click', () => switchTab('plan'));
  $('filterClearPickBtn').addEventListener('click', () => setPickedIds([]));
  $('planGoFilterBtn').addEventListener('click', () => switchTab('filter'));
  $('fCheckAll').addEventListener('change', () => {
    const ids = new Set(((S && S.picked) || []).map(x => String(x.teachId)));
    (filterShown || []).forEach(c => { if ($('fCheckAll').checked) ids.add(String(c.teachId)); else ids.delete(String(c.teachId)); });
    setPickedIds([...ids]);
  });
  $('planRunBtn').addEventListener('click', () => runPlan(0));
  $('planClearBtn').addEventListener('click', () => { planResp = null; setPickedIds([]); renderPlanResult(); });
  $('grabStartBtn').addEventListener('click', startGrab);
  $('grabStopBtn').addEventListener('click', stopGrab);
  $('queueClearBtn').addEventListener('click', async () => { try { await postJSON('/api/queue_clear', {}); toast('队列已清空'); await refreshState(); } catch (e) { toast(e.message, true); } });
  $('setSaveBtn').addEventListener('click', saveSettings);
  $('setLoginBtn').addEventListener('click', saveLogin);
  $('setCookie').addEventListener('input', () => { cookieDirty = true; });
  $('loginCodeBtn').addEventListener('click', loadLoginCode);
  $('loginPwdBtn').addEventListener('click', doPasswordLogin);
  $('loginCaptcha').addEventListener('click', loadLoginCode);
  $('loginPass').addEventListener('keydown', e => { if (e.key === 'Enter') doPasswordLogin(); });
  $('loginCode').addEventListener('keydown', e => { if (e.key === 'Enter') doPasswordLogin(); });
  $('watchAddBtn').addEventListener('click', () => addWatchQuery());
  $('watchQuery').addEventListener('keydown', e => { if (e.key === 'Enter') addWatchQuery(); });
  $('watchRefreshBtn').addEventListener('click', watchCheckNow);
  $('watchNotifBtn').addEventListener('click', requestWatchNotify);
  $('alertsReadBtn').addEventListener('click', async () => {
    try { await postJSON('/api/alerts_read', {}); await refreshState(); } catch (e) { toast(e.message, true); }
  });
  $('tourOpenBtn').addEventListener('click', () => openTour(0));
  $('tourClose').addEventListener('click', closeTour);
  $('tourSkip').addEventListener('click', closeTour);
  $('tourPrev').addEventListener('click', () => { if (tourIndex > 0) { tourIndex--; renderTour(); } });
  $('tourNext').addEventListener('click', () => {
    if (tourIndex < TOUR_STEPS.length - 1) { tourIndex++; renderTour(); }
    else closeTour();
  });
  $('tourStepList').addEventListener('click', e => {
    const step = e.target.closest('[data-tour-step]');
    if (step) { tourIndex = +step.dataset.tourStep; renderTour(); }
  });
  $('tourMask').addEventListener('click', e => { if (e.target === $('tourMask')) closeTour(); });
  document.addEventListener('keydown', e => {
    if ($('tourMask').hidden) return;
    if (e.key === 'Escape') { closeTour(); return; }
    if (e.key === 'ArrowRight' && tourIndex < TOUR_STEPS.length - 1) { tourIndex++; renderTour(); }
    if (e.key === 'ArrowLeft' && tourIndex > 0) { tourIndex--; renderTour(); }
  });

  document.body.addEventListener('click', e => {
    const pg = e.target.closest('[data-plan-page]');
    if (pg) { if (pg.disabled) return; loadPlanPage(+pg.dataset.planPage); return; }
    const ps = e.target.closest('[data-plan-step]');
    if (ps) { if (ps.disabled) return; stepPlanPreview(+ps.dataset.planStep); return; }
    const pv = e.target.closest('[data-plan-preview]');
    if (pv) { planPreview = +pv.dataset.planPreview; renderPlanResult(); return; }
    const add = e.target.closest('[data-queue-add]');
    if (add) { addQueue([add.dataset.queueAdd]); return; }
    const rm = e.target.closest('[data-queue-remove]');
    if (rm) { postJSON('/api/queue_remove', { teachId: rm.dataset.queueRemove }).then(() => refreshState()).then(refreshTableViews).catch(err => toast(err.message, true)); return; }
    const ca = e.target.closest('[data-cancel-apply]');
    if (ca) { cancelApply(ca.dataset.cancelApply); return; }
    const wa = e.target.closest('[data-watch-add]');
    if (wa) { addWatchQuery(wa.dataset.watchAdd); return; }
    const wr = e.target.closest('[data-watch-remove]');
    if (wr) { postJSON('/api/watch_remove', { teachId: wr.dataset.watchRemove }).then(() => { toast('已取消关注'); return refreshState(); }).then(refreshTableViews).catch(err => toast(err.message, true)); return; }
    const pq = e.target.closest('[data-plan-queue]');
    if (pq) {
      const sol = planResp.solutions[+pq.dataset.planQueue];
      const ids = (sol.items || []).filter(x => !(x.hasApplied || x.hasSelected)).map(x => x.teachId);
      if (!ids.length) { toast('该方案全部课程都已在当前课表，无需加入队列'); return; }
      addQueue(ids); return;
    }
  });
  document.body.addEventListener('change', e => {
    if (e.target.matches('[data-filter-pick]')) {
      const ids = new Set(((S && S.picked) || []).map(x => String(x.teachId)));
      if (e.target.checked) ids.add(e.target.dataset.filterPick); else ids.delete(e.target.dataset.filterPick);
      setPickedIds([...ids]); return;
    }
    if (e.target.matches('[data-queue-toggle]')) {
      postJSON('/api/queue_toggle', { teachId: e.target.dataset.queueToggle, enabled: e.target.checked }).then(refreshState).catch(err => toast(err.message, true));
    }
  });

  $('fRequired').checked = false;
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refreshState(); });
  refreshState().then(() => {
    if (S && S.facets) buildFacets();
    loadCatalog(1);
    loadFilter();
  });
  setInterval(() => { if (!document.hidden) refreshState(); }, 1200);
}

document.addEventListener('DOMContentLoaded', init);
