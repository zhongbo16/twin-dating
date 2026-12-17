// Twin dating prototype: plain JS, hash routes, at most 3 features per page.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const view = $('#view');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

let UID = null;
try { UID = localStorage.getItem('uid'); } catch (e) { /* storage blocked */ }
function setUid(u) { UID = u; try { u ? localStorage.setItem('uid', u) : localStorage.removeItem('uid'); } catch (e) {} }

async function api(path, body) {
  const url = body ? path : path + (path.includes('?') ? '&' : '?') + 'uid=' + encodeURIComponent(UID || '');
  const opts = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ uid: UID, ...body }) } : {};
  const r = await fetch(url, opts);
  const j = await r.json().catch(() => ({ error: 'Bad response from server' }));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
let OPTIONS = null;
const options = async () => OPTIONS || (OPTIONS = await api('/api/options'));

function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 3000);
}
function setPage(text, working = false) {
  $('#st-page').textContent = text;
  $('#st-dot').className = 'dot' + (working ? ' work' : '');
}

// ---------- small building blocks ----------
const av = (p, size = '') => `<span class="av ${size ? 's' + size : ''}" style="background:linear-gradient(135deg,${p.color[0]},${p.color[1]})">${esc(p.initial || (p.name || '?')[0])}</span>`;
const pctClass = (s) => (s == null ? 'none' : s >= 80 ? '' : s >= 65 ? 'good' : 'some');
const pct = (s) => `<span class="pct ${pctClass(s)}">${s ?? '–'}%</span>`;
const sigClass = { '+': 'plus', '~': 'tilde', '−': 'tilde' }; // differences are things to talk about, never red
const sig = (tag) => `<span class="sig ${sigClass[tag.sign] || 'todo'}">${esc(tag.label)}</span>`;
const typeIcon = { coffee: '☕️', walk: '🌿', culture: '📚', activity: '🧗', food: '🧺' };
const tier = (s) => (s >= 80 ? 'Strong match' : s >= 65 ? 'Good match' : 'Some common ground');
const typing = (mine = false) => `<div class="typing ${mine ? 'me' : ''}"><b></b><b></b><b></b></div>`;
const scrollEnd = () => window.scrollTo(0, document.body.scrollHeight);

// ---------- status line (every page) ----------
async function pollStatus() {
  try {
    const s = await api('/api/status');
    const l = s.llm, ai = $('#st-ai');
    ai.className = 'ai ' + (!l.ok ? 'off' : l.busy ? 'busy' : 'ok');
    ai.title = l.ok ? (l.busy ? `${l.model}: ${l.label}` : `${l.model} ready`) : l.msg;
    $('#st-ai-text').textContent = l.ok ? 'AI' : 'AI offline';
    const j = s.job, live = $('#st-live');
    const here = location.hash || '#/home';
    const showLive = j && j.running && j.live && here !== `#/twin/${j.live}` && here !== '#/home';
    live.hidden = !showLive;
    if (showLive) live.href = `#/twin/${j.live}`;
  } catch (e) {
    $('#st-ai').className = 'ai off';
    $('#st-ai-text').textContent = 'Server offline';
  }
}
setInterval(pollStatus, 1500);

// ---------- router ----------
let token = 0, timer = null, lastHTML = '';
function every(ms, fn, alive) { clearInterval(timer); timer = setInterval(() => { if (alive()) fn(); }, ms); }
function stopTimer() { clearInterval(timer); timer = null; }
function render(html) { // only touch the DOM when something changed, so clicks are never swallowed
  if (html === lastHTML) return false;
  lastHTML = html; view.innerHTML = html; return true;
}

const TABS = ['home', 'twins', 'ai', 'matches', 'me'];
const GROUP = { twin: 'twins', why: 'twins', meet: 'home', status: 'home', chat: 'matches', checkin: 'matches', profile: 'me', setup: 'me', onboard: 'me' };
const routes = [
  [/^#\/start$/, pageStart], [/^#\/onboard$/, pageOnboard], [/^#\/onboard\/(\w+)$/, pageOnboard], [/^#\/profile$/, pageProfile], [/^#\/setup$/, pageSetup],
  [/^#\/home$/, pageHome], [/^#\/twins$/, pageTwins], [/^#\/twin\/(\w+)$/, pageTwin], [/^#\/why\/(\w+)$/, pageWhy],
  [/^#\/meet\/(\w+)$/, pageMeet], [/^#\/status\/(\w+)$/, pageStatus], [/^#\/chat\/(\w+)$/, pageChat],
  [/^#\/ai$/, pageAI], [/^#\/matches$/, pageMatches], [/^#\/checkin\/(\w+)$/, pageCheckin], [/^#\/me$/, pageMe],
];

async function route() {
  stopTimer();
  const my = ++token, alive = () => my === token;
  const h = location.hash || '#/home';
  if (!UID && h !== '#/start') return location.replace('#/start');
  let me = null;
  if (UID) { try { me = await api('/api/me'); } catch (e) { setUid(null); return location.replace('#/start'); } }
  if (!alive()) return;
  if (me && !me.onboarded && !['#/start', '#/onboard', '#/profile'].includes(h)) return location.replace('#/onboard');
  if (me && me.onboarded && !me.agent && !['#/start', '#/onboard', '#/profile', '#/setup'].includes(h)) return location.replace('#/setup');
  const seg = h.split('/')[1] || 'home';
  const tabsOn = !!(me && me.agent) && seg !== 'start';
  $('#tabs').hidden = !tabsOn;
  $('.app').classList.toggle('no-tabs', !tabsOn);
  $('#back').hidden = TABS.includes(seg) || seg === 'start';
  $$('#tabs a').forEach((a) => a.classList.toggle('on', a.dataset.r === (GROUP[seg] || seg)));
  pollStatus();
  for (const [rx, fn] of routes) {
    const m = h.match(rx);
    if (!m) continue;
    lastHTML = '';
    view.innerHTML = '';
    try { await fn({ me, args: m.slice(1), alive }); } catch (e) {
      if (alive()) render(`<div class="card"><h2>Something went wrong</h2><p class="muted">${esc(e.message)}</p><a class="btn secondary" href="#/home">Go to Today</a></div>`);
      setPage('Something went wrong on this page');
    }
    return;
  }
  location.replace('#/home');
}
window.addEventListener('hashchange', () => { window.scrollTo(0, 0); route(); });
$('#back').onclick = () => (history.length > 1 ? history.back() : (location.hash = '#/home'));

// ================================================================ pages

// ---------- Start ----------
async function pageStart({ alive }) {
  setPage('Welcome');
  const { users } = await api('/api/users');
  if (!alive()) return;
  const others = users.filter((u) => !u.demo);
  const demo = users.find((u) => u.id === 'demo_alex');
  render(`<div class="hero">
      <div class="pair">${av({ color: ['#FF375F', '#FF7A8A'], initial: '✦' }, 64)}${av({ color: ['#5E5CE6', '#8E7CF0'], initial: '✦' }, 64)}</div>
      <h1>Your twin meets theirs first.</h1>
      <p class="sub">One or two people a day. Meet when it feels right.</p>
    </div>
    <div class="stack"><button class="btn primary" id="new">Get started</button>
      ${demo ? '<button class="btn secondary" id="demo">Try the demo as Alex</button>' : ''}</div>
    ${others.length ? `<h3>Continue as</h3><div class="list">${others.map((u) => `<a class="row" data-u="${esc(u.id)}">${av({ color: u.color, name: u.name }, 32)}<div class="grow title">${esc(u.name)}</div></a>`).join('')}</div>` : ''}`);
  $('#new').onclick = async () => { $('#new').disabled = true; const { uid } = await api('/api/users', {}); setUid(uid); location.hash = '#/onboard'; };
  if ($('#demo')) $('#demo').onclick = () => { setUid('demo_alex'); location.hash = '#/home'; };
  $$('[data-u]').forEach((r) => (r.onclick = () => { setUid(r.dataset.u); location.hash = '#/home'; }));
}

// ---------- Onboarding: chat, essentials first ----------
async function pageOnboard({ me, args: [key] = [], alive }) {
  let v = await api('/api/onboard');
  if (me.agent && (key || !v.finished || v.more)) v = await api('/api/onboard/resume', key ? { key } : {});
  if (!alive()) return;
  const draw = (busy) => {
    const progress = !v.done ? `Question ${v.step + 1} of 5` : v.finished ? 'Your twin knows you well' : `Your twin knows you ${v.completeness}%`;
    setPage(busy ? 'Reading your answer…' : progress, busy);
    const bar = v.done ? v.completeness : (v.step / 5) * 40;
    render(`<h1>${v.done ? 'Teach your twin' : 'Getting to know you'}</h1>
      <div class="flex small muted" style="margin:4px 0 14px"><div class="meter" style="flex:1"><i style="width:${bar}%"></i></div>${esc(progress)}</div>
      <div class="thread">${v.messages.map((m) => `<div class="bubble ${m.from === 'user' ? 'me' : ''}">${esc(m.text)}</div>`).join('')}${busy ? typing() : ''}</div>
      ${v.done && !v.has_twin && v.step > v.checkpoint ? '<a class="btn primary" href="#/setup" style="margin-top:14px">Set up my twin</a>' : ''}
      ${!v.finished ? `<div class="chips">${v.chips.map((c) => `<button class="chip ${c === 'Skip' ? 'skip' : ''}" data-chip="${esc(c)}" ${busy ? 'disabled' : ''}>${esc(c)}</button>`).join('')}</div>
        <form class="composer" id="f"><input id="t" placeholder="Type anything…" autocomplete="off" ${busy ? 'disabled' : ''}><button class="send" ${busy ? 'disabled' : ''}>↑</button></form>`
        : '<a class="btn secondary" href="#/home" style="margin-top:14px">Back to Today</a>'}
      ${v.learned.length ? `<details style="margin-top:12px"><summary>What I know so far (${v.learned.length})</summary><div class="list" style="margin-top:8px">${v.learned.map(([k, val]) => `<div class="field"><label class="muted small">${esc(k)}</label><span class="small">${esc(val)}</span></div>`).join('')}</div></details>` : ''}`);
    scrollEnd();
    if (busy || v.finished) return;
    $('#t').focus();
    $('#f').onsubmit = (e) => { e.preventDefault(); send($('#t').value, false); };
    $$('[data-chip]').forEach((b) => (b.onclick = () => send(b.dataset.chip, true)));
  };
  async function send(text, chip) {
    if (!text.trim()) return;
    v.messages.push({ from: 'user', text }); draw(true);
    try {
      v = await api('/api/onboard', { text, chip });
      if (v.start_now && !v.has_twin) { location.hash = '#/setup'; return; }
    } catch (e) { toast(e.message); v.messages.pop(); }
    if (alive()) draw(false);
  }
  draw(false);
}

// ---------- Profile (edit everything) ----------
async function pageProfile({ me, alive }) {
  const o = await options();
  if (!alive()) return;
  const p = me.prefs || {};
  setPage('Edit what your twin knows');
  const sel = (name, items, cur) => `<select name="${name}">${items.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(cur) ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
  const pace = o.pace.map((l, i) => [i + 1, l]);
  const toggles = (name, items, cur) => `<div class="chips" style="margin:6px 0 0">${items.map(([v, l]) => `<button type="button" class="chip ${cur.includes(v) ? 'on' : ''}" data-t="${name}" data-v="${esc(v)}">${esc(l)}</button>`).join('')}</div>`;
  render(`<h1>Profile</h1><p class="sub">Your twin uses this to chat like you.</p>
    <form id="pf">
    <h3>Basics</h3><div class="list">
      <div class="field"><label>Name</label><input name="name" value="${esc(p.name || '')}"></div>
      <div class="field"><label>Age</label><input name="age" type="number" min="18" max="99" value="${esc(p.age || 28)}"></div>
      <div class="field"><label>I am</label>${sel('gender', Object.entries(o.genders), p.gender || 'woman')}</div>
      <div class="field col"><label>Looking for</label>${toggles('seeking', Object.entries(o.genders), p.seeking || [])}</div>
      <div class="field"><label>Lives in</label>${sel('location', o.neighborhoods.map((n) => [n, n]), p.location || 'Downtown')}</div>
    </div>
    <h3>Who you'd like to meet</h3><div class="list">
      <div class="field"><label>Ages</label><input name="age_min" type="number" min="18" max="99" value="${esc(p.age_min || 24)}" style="max-width:60px"> – <input name="age_max" type="number" min="18" max="99" value="${esc(p.age_max || 34)}" style="max-width:60px;flex:none"></div>
      <div class="field"><label>Travels up to</label>${sel('max_distance', [2, 5, 8, 10, 15, 25, 50].map((x) => [x, x + ' mi']), p.max_distance || 10)}</div>
      <div class="field"><label>Clicks with</label>${sel('partner_pace', pace, p.partner_pace || 3)}</div>
    </div>
    <h3>About you</h3><div class="list">
      <div class="field"><label>Loves</label><input name="interests" value="${esc((p.interests || []).join(', '))}" placeholder="coffee, hiking"></div>
      <div class="field col"><label>Values</label>${toggles('values', o.values.map((x) => [x, x[0].toUpperCase() + x.slice(1)]), p.values || [])}</div>
      <div class="field"><label>Pace</label>${sel('my_pace', pace, p.my_pace || 3)}</div>
      <div class="field"><label>Work hrs / week</label><input name="work_hours" type="number" min="0" max="100" value="${esc(p.work_hours ?? 40)}"></div>
      <div class="field"><label>Hoping for</label>${sel('goal', Object.entries(o.goals), p.goal || 'see')}</div>
      <div class="field col"><label>First meet</label>${toggles('first_meet', Object.entries(o.meet), p.first_meet || [])}</div>
      <div class="field"><label>Texts like</label>${sel('style', Object.entries(o.styles), p.style || 'warm')}</div>
      <div class="field col"><label>Something very you</label><textarea name="story" rows="2" placeholder="A habit or a small story">${esc(p.story || '')}</textarea></div>
    </div></form>
    <button class="btn primary" id="save">${me.agent ? 'Save' : 'Continue'}</button>`);
  $$('[data-t]').forEach((b) => (b.onclick = () => b.classList.toggle('on')));
  $('#save').onclick = async () => {
    const f = new FormData($('#pf'));
    const data = Object.fromEntries(['name', 'age', 'gender', 'location', 'age_min', 'age_max', 'max_distance', 'my_pace', 'partner_pace', 'work_hours', 'goal', 'interests', 'style', 'story'].map((k) => [k, f.get(k)]));
    for (const k of ['seeking', 'values', 'first_meet']) data[k] = $$(`[data-t="${k}"].on`).map((b) => b.dataset.v);
    if (!data.seeking.length) return toast('Pick who you’d like to meet');
    setPage('Saving…', true);
    try { await api('/api/prefs', { prefs: data }); } catch (e) { return toast(e.message); }
    toast('Saved');
    location.hash = me.agent ? '#/me' : '#/setup';
  };
}

// ---------- Twin setup ----------
async function pageSetup({ me, alive }) {
  if (!alive()) return;
  const a = me.agent || { share: { pace: true, lifestyle: true, interests: true, looking_for: true, neighborhood: false, job: true, story: true } };
  setPage(me.agent ? 'What your twin may share' : 'One last step');
  const rows = [['job', 'What I do for work'], ['pace', 'How fast I open up'], ['lifestyle', 'My weekly rhythm'], ['interests', 'What I love doing'],
    ['looking_for', 'My values & hopes'], ['story', 'My story (off: save it for in person)'], ['neighborhood', 'My neighborhood']];
  render(`<div class="center" style="padding-top:16px">${av({ color: me.color, name: me.prefs.name }, 96)}
      <h1>${me.agent ? 'Your twin' : 'Meet your twin'}</h1>
      <p class="sub">It texts like you, so other people's twins get to know you before you do. You always make the final call.</p></div>
    <h3>Your twin may share</h3>
    <div class="list">${rows.map(([k, l]) => `<div class="field"><label>${esc(l)}</label><label class="switch"><input type="checkbox" data-s="${k}" ${a.share[k] ? 'checked' : ''}><span></span></label></div>`).join('')}</div>
    <p class="small muted" style="margin:0 4px 18px">Never shared: photos, contact details, workplace, last name, exact location, or your check-ins.</p>
    <button class="btn primary" id="go">${me.agent ? 'Save' : 'Let my twin start chatting'}</button>`);
  $('#go').onclick = async () => {
    $('#go').disabled = true; setPage('Saving…', true);
    try {
      await api('/api/agent', { agent: { share: Object.fromEntries($$('[data-s]').map((c) => [c.dataset.s, c.checked])) } });
      if (!me.agent) await api('/api/run', {});
    } catch (e) { $('#go').disabled = false; return toast(e.message); }
    location.hash = me.agent ? '#/me' : '#/home';
  };
}

// ---------- Today (home) ----------
async function pageHome({ alive }) {
  let started = false;
  const load = async () => {
    const t = await api('/api/today');
    if (!alive()) return;
    if ((!t.run || t.run === 'error') && !t.paused && !started) { started = true; try { await api('/api/run', {}); } catch (e) { toast(e.message); } return load(); }
    const running = t.run === 'running';
    setPage(t.paused ? 'Matching is paused' : running ? `Your twin is having first chats (${Math.min(t.job.done + 1, t.job.total || 1)} of ${t.job.total || '…'})`
      : t.cards.length ? `${t.cards.length} ${t.cards.length > 1 ? 'picks' : 'pick'} for today`
      : (t.empty || {}).reason === 'met_everyone' ? 'Your twin has met everyone who fits' : 'No strong fits today', running);
    const L = t.live;
    const liveCard = L ? `<div class="card">
        <div class="flex"><div class="pair">${av({ color: t.me.color, name: t.me.name }, 32)}${av(L, 32)}</div>
          <div class="grow"><b>Your twin is chatting with ${esc(L.name)}</b><div class="small muted">First chat ${t.job.done + 1} of ${t.job.total}</div></div><span class="live-pill">LIVE</span></div>
        <div class="thread" style="margin:10px 0">${L.lines.map((m) => `<div class="bubble ${m.mine ? 'me' : ''}">${esc(m.text)}</div>`).join('')}${L.typing ? typing() : ''}</div>
        <a class="btn secondary" href="#/twin/${L.talk}">Watch live</a></div>`
      : running ? `<div class="card flex"><span class="dot work"></span><span>Your twin is finding people who fit…</span></div>` : '';
    const label = { sent: 'You said yes', mutual: "It's mutual", closed: 'Closed quietly', you_passed: 'Skipped' };
    const picks = t.cards.map((c) => `<div class="card">
        <div class="flex">${av(c.person, 64)}<div class="grow"><h2>${esc(c.person.name)}, ${esc(c.person.age)}</h2>
          <div class="small muted">${esc(c.person.job || '')}${c.person.job ? ' · ' : ''}${c.person.distance < 0.5 ? 'your neighborhood' : esc(c.person.distance) + ' mi away'}</div></div>${pct(c.score)}</div>
        <div class="wrap" style="margin:12px 0">${c.why.map((w) => `<span class="sig plus">${esc(w)}</span>`).join('')}</div>
        ${c.point ? `<p class="small point">💬 ${esc(c.point)}</p>` : ''}
        ${c.not_yet ? `<p class="small" style="color:#8A5300">Your twins said ${esc(c.topic || 'one difference')} is worth a real talk first.</p>` : ''}
        <p class="small">${typeIcon[c.meetup.type] || '☕️'} ${esc(c.meetup.activity)} at <b>${esc(c.meetup.venue)}</b> · ${esc(c.meetup.time)}</p>
        <div class="btn-row"><a class="btn secondary" href="#/twin/${c.talk}">Read their chat</a>
          ${c.decision.state === 'undecided' ? `<a class="btn primary" href="#/meet/${c.talk}">${c.not_yet ? 'Talk first' : 'Plan to meet'}</a>` : `<a class="btn primary" href="#/status/${c.talk}">${esc(label[c.decision.state])}</a>`}</div></div>`).join('');
    const Q = t.questions || [];
    const askCard = !running && Q.length ? `<div class="card"><b>Your twin couldn’t answer for you</b>
        <p class="small muted">Came up with ${esc(Q[0].with.join(' and '))}. Answer so your twin knows next time, or keep it for in person.</p>
        ${Q.map((q) => `<div style="margin-top:12px"><div class="small"><b>${esc(q.label[0].toUpperCase() + q.label.slice(1))}</b></div>
          <div class="btn-row" style="margin-top:8px"><a class="btn small secondary" href="#/onboard/${q.key}">Answer</a><button class="btn small secondary" data-keep="${q.key}">Keep for in person</button></div></div>`).join('')}</div>` : '';
    render(`<h1>Today</h1><p class="sub">${esc(t.day)}</p>
      ${liveCard}
      ${running ? '' : picks || emptyCard(t)}
      ${askCard}
      ${running ? '' : `<p class="small muted center" style="margin-top:16px">New picks tomorrow at 9 AM · ${t.stats.talked} first chats today · <a href="#/twins">see all</a></p>`}`);
    $$('[data-keep]').forEach((b) => (b.onclick = async () => {
      b.disabled = true;
      try { await api('/api/questions/keep', { key: b.dataset.keep }); toast('Kept for in person'); load(); } catch (e) { toast(e.message); b.disabled = false; }
    }));
    if (running) every(1500, load, alive); else stopTimer();
  };
  await load();
}

// Today with no picks: say the true reason, and what happens next.
function emptyCard(t) {
  const e = t.empty || {};
  if (e.reason === 'met_everyone') {
    return `<div class="card center"><h2>Your twin has met everyone who fits right now</h2>
      <p class="muted">New people join over time, and your twin checks back in with earlier chats after a week${e.back_on ? ` (from ${esc(e.back_on)})` : ''}.</p>
      <a class="btn secondary" href="#/twins">See your twin's chats</a></div>`;
  }
  if (e.reason === 'no_strong_fit') {
    return `<div class="card center"><h2>No strong fits today</h2>
      <p class="muted">Your twin had ${t.stats.talked} first ${t.stats.talked === 1 ? 'chat' : 'chats'}, but none felt right enough to suggest. Quality over quantity.</p>
      <a class="btn secondary" href="#/twins">See today's chats</a></div>`;
  }
  return `<div class="card center"><h2>No one in range today</h2>
    <p class="muted">Widening distance or age range can help.</p><a class="btn secondary" href="#/profile">Edit profile</a></div>`;
}

// ---------- Twins (all first chats) ----------
async function pageTwins({ alive }) {
  let showAll = false;
  const row = (t, quiet) => `<a class="row ${quiet ? 'quiet' : ''}" href="#/twin/${t.id}">${av(t)}
      <div class="grow"><div class="title">${esc(t.name)} ${t.status === 'live' ? '<span class="live-pill">LIVE</span>' : t.status === 'suggested' ? '<span class="small muted">· pick</span>' : ''}</div>
        <div class="preview">${t.status === 'live' ? esc(t.last) : t.status === 'passed' ? esc(t.reason) : `${tier(t.score)} · ${esc(t.last)}`}</div></div>
      ${t.status === 'passed' ? '' : t.status === 'live' ? '' : pct(t.score)}</a>`;
  const load = async () => {
    const { talks } = await api('/api/talks');
    if (!alive()) return;
    const live = talks.filter((t) => t.status === 'live');
    const good = [], goodSeen = new Set();
    for (const t of talks) if (t.fit && !goodSeen.has(t.pid)) { goodSeen.add(t.pid); good.push(t); } // a twin may check back in: one row per person
    const seen = new Set([...live, ...good].map((t) => t.pid)), rest = [];
    for (const t of talks) if (t.status !== 'live' && !t.fit && !seen.has(t.pid)) { seen.add(t.pid); rest.push(t); } // each person once, latest first
    setPage(live.length ? 'A first chat is live right now' : good.length ? `${good.length} good ${good.length > 1 ? 'fits' : 'fit'} so far` : 'Your twin is still looking', live.length > 0);
    const changed = render(`<h1>Twins</h1><p class="sub">Your twin's best first chats.</p>
      ${live.length || good.length ? `<div class="list">${[...live, ...good].map((t) => row(t)).join('')}</div>`
        : '<div class="card center"><p class="muted">Good fits show up here after your twin\'s first chats.</p></div>'}
      ${rest.length ? (showAll
        ? `<h3>Everyone else</h3><div class="list">${rest.map((t) => row(t, true)).join('')}</div><p class="center small"><a id="all">Hide</a></p>`
        : `<p class="center small"><a id="all" class="muted">Show everyone else (${rest.length})</a></p>`) : ''}`);
    if (changed && $('#all')) $('#all').onclick = () => { showAll = !showAll; load(); };
    if (live.length) every(1500, load, alive); else stopTimer();
  };
  await load();
}

// ---------- One twin chat (the magic moment) ----------
async function pageTwin({ me, args: [id], alive }) {
  let v, replay = null, seen = -1;
  const topics = ['interests', 'pace', 'lifestyle', 'values', 'logistics'];
  const draw = () => {
    const live = v.status === 'live';
    const msgs = replay === null ? v.messages : v.messages.slice(0, replay);
    const tags = Object.fromEntries(msgs.filter((m) => m.tag).map((m) => [m.tag.topic, m.tag]));
    const score = v.score && replay === null ? v.score.total : (Object.keys(tags).length ? v.live_score : null);
    setPage(live ? `Live · message ${Math.min(v.messages.length + 1, v.total_messages)} of ${v.total_messages}`
      : v.status === 'passed' ? 'Your twins didn\'t chat this time' : replay !== null ? 'Replaying their first chat' : `Finished · ${v.score.total}% match`, live);
    const fresh = msgs.length > seen; seen = msgs.length;
    const changed = render(`<div class="card center">
        <div class="pair">${av(v.me, 64)}${av(v.person, 64)}</div>
        <h2 style="margin-top:10px">You & ${esc(v.person.name)}</h2>
        <div class="small muted">${live ? '<span class="live-pill">LIVE</span> ' : ''}Your twins' first chat</div>
        ${v.status === 'passed' ? '' : `<div style="margin:10px 0 6px"><span class="big-score">${score ?? '–'}</span><span class="muted">%</span></div>
        <div class="wrap" style="justify-content:center">${topics.map((k) => (tags[k] ? sig(tags[k]) : `<span class="sig todo">${esc(v.topic_labels[k])}</span>`)).join('')}</div>`}
      </div>
      ${v.status === 'passed' ? `<div class="card center"><p><b>${esc(v.reason)}.</b></p><p class="small muted">Twins check age, distance and fit before chatting, so nobody's time is wasted.</p></div>`
        : `<div class="thread">${msgs.map((m, i) => `<div class="bubble ${m.mine ? 'me' : ''} ${fresh && i === msgs.length - 1 ? 'pop' : ''}">${esc(m.text)}</div>${m.tag ? `<div class="under ${m.mine ? 'me' : ''}">${sig(m.tag)}</div>` : ''}`).join('')}
          ${v.typing && replay === null ? typing(v.typing === 'mine') : ''}</div>`}
      ${v.status === 'done' && v.points && replay === null ? leftOpen(v.points) : ''}
      ${v.status === 'done' ? `<div class="stack" style="margin-top:16px">
          ${v.suggested ? `<a class="btn primary" href="#/${v.decision.state === 'undecided' ? 'meet' : 'status'}/${id}">${v.decision.state === 'undecided' ? 'Plan to meet' : 'See status'}</a>` : ''}
          <div class="btn-row"><a class="btn secondary" href="#/why/${id}">What to ask</a><button class="btn secondary" id="replay">${replay === null ? 'Replay' : 'Stop'}</button></div></div>`
        : live ? '<p class="note">Only what each person allowed is shared.</p>' : ''}`);
    if (!changed) return;
    if (live || replay !== null) scrollEnd();
    const rb = $('#replay');
    if (rb) rb.onclick = () => {
      if (replay !== null) { replay = null; stopTimer(); return draw(); }
      replay = 0; seen = 0; window.scrollTo(0, 0); draw();
      every(1300, () => { replay++; if (replay > v.messages.length) { replay = null; stopTimer(); } draw(); }, alive);
    };
  };
  const load = async () => {
    v = await api(`/api/talk?id=${id}`);
    if (!alive()) return;
    draw();
    if (v.status === 'live') every(1000, load, alive); else if (replay === null) stopTimer();
  };
  await load();
}

const pointRow = (icon, cls, text, ask) => `<div class="reason"><i class="${cls}">${icon}</i><div>${esc(text)}${ask ? `<div class="ask">“${esc(ask)}”</div>` : ''}</div></div>`;
const leftOpen = (P) => {
  const rows = [...P.diff.map((x) => pointRow('↔', 'warn', x.text)), ...P.open.map((x) => pointRow('?', 'unk', x.text))].slice(0, 3);
  return `<div class="card" style="margin-top:16px"><b>Left for you two to talk about</b>
    ${rows.length ? rows.join('') : '<p class="small muted">Nothing big left open.</p>'}</div>`;
};

// ---------- What to talk about (why you match) ----------
async function pageWhy({ args: [id], alive }) {
  const v = await api(`/api/talk?id=${id}`);
  if (!alive()) return;
  if (!v.score) { setPage('Still chatting'); render(`<div class="card center"><p>Their twins are still chatting.</p><a class="btn secondary" href="#/twin/${id}">Watch</a></div>`); return; }
  const s = v.score, n = v.person.name, unknown = s.unknown || [];
  const P = v.points || { diff: [], open: [], story: null, own_gaps: [] };
  const share = s.chat_share ?? (s.by_model ? 15 : 0);
  setPage(`What to talk about with ${n}`);
  const order = ['pace', 'values', 'lifestyle', 'interests', 'communication', 'logistics'];
  const nothing = !P.diff.length && !P.open.length && !P.story;
  const bar = (k) => unknown.includes(k)
    ? `<div class="flex small" style="justify-content:space-between"><span>${esc(v.topic_labels[k])} <span class="muted">· ${Math.round(v.weights[k] * 100)}%</span></span><span class="muted">Not shared yet</span></div><div class="meter" style="margin:4px 0 10px"><i style="width:0"></i></div>`
    : `<div class="flex small" style="justify-content:space-between"><span>${esc(v.topic_labels[k])} <span class="muted">· ${Math.round(v.weights[k] * 100)}%</span></span><b>${s.sub[k]}</b></div><div class="meter" style="margin:4px 0 10px"><i style="width:${s.sub[k]}%"></i></div>`;
  render(`<div class="card center"><div class="pair">${av(v.me, 64)}${av(v.person, 64)}</div>
      <div style="margin-top:10px"><span class="big-score">${s.total}</span><span class="muted">%</span></div>
      <div class="muted">${tier(s.total)} · based on ${6 - unknown.length} of 6 areas</div>
      <p style="margin-top:12px">“${esc(s.summary)}”</p></div>
    <h3>Worth talking about</h3>
    <div class="card">
      ${P.diff.map((x) => pointRow('↔', 'warn', x.text, x.ask)).join('')}
      ${P.open.map((x) => pointRow('?', 'unk', x.text, x.ask)).join('')}
      ${P.story ? pointRow('★', 'story', `Something very ${n}: ${P.story.text}`, null) : ''}
      ${nothing ? '<p class="small muted">Nothing big left open. Enjoy the first meet.</p>' : ''}
      ${P.own_gaps.length ? `<p class="small muted" style="margin-top:8px">Your twin couldn't speak for you on ${esc(P.own_gaps.join(', '))}. <a href="#/onboard">Teach it</a></p>` : ''}
    </div>
    <details class="card"><summary>Why ${s.total}%</summary><div style="margin-top:10px">
      ${s.why.map((w) => `<div class="reason"><i class="ok">✓</i>${esc(w)}</div>`).join('')}
      <div style="margin-top:10px">${order.map(bar).join('')}</div>
      <p class="small muted">${100 - share}% comes from your two profiles, ${share}% from how the twins' chat went. The twins only know what you both shared, so their chat's real job is finding what to ask. Areas not shared yet count as neutral.</p></div></details>
    ${v.suggested ? `<a class="btn primary" href="#/${v.decision.state === 'undecided' ? 'meet' : 'status'}/${id}">${v.decision.state === 'undecided' ? 'Plan to meet' : 'See status'}</a>` : ''}`);
}

// ---------- First meet plan + your answer ----------
async function pageMeet({ args: [id], alive }) {
  let v = await api(`/api/talk?id=${id}`);
  if (!v.meetup) throw new Error('This chat has no meetup plan yet.');
  const draw = () => {
    const m = v.meetup, n = v.person.name, open = v.decision.state === 'undecided';
    setPage(open ? 'Your answer stays private unless it’s mutual' : 'You already answered');
    render(`<h1>First meet</h1><p class="sub">With ${esc(n)}. Low pressure, easy to leave.</p>
      <div class="card">
        <div class="flex"><span style="font-size:36px">${typeIcon[m.type] || '☕️'}</span><div class="grow"><h2>${esc(m.activity)} at ${esc(m.venue)}</h2><div class="small muted">${esc(m.duration)}</div></div></div>
        <p class="small muted" style="margin:10px 0">${m.from_you} mi from you · ${m.from_them} mi from ${esc(n)}</p>
        <div class="seg">${m.time_options.map((t) => `<button data-time="${esc(t)}" class="${t === m.time ? 'on' : ''}" ${open ? '' : 'disabled'}>${esc(t.replace(':00', ''))}</button>`).join('')}</div>
        <p class="small">${esc(m.why_ai || m.why)}</p>
        ${open ? `<details><summary>Other ideas nearby</summary><div class="chips">${m.alternatives.map((a) => `<button class="chip" data-venue="${esc(a.name)}">${esc(a.name)}</button>`).join('')}</div></details>` : ''}
      </div>
      ${open ? `<div class="stack"><button class="btn primary" data-c="meet">I'd like to meet ${esc(n)}</button>
          <button class="btn secondary" data-c="chat">Chat first</button><button class="btn plain" data-c="no">Not for me</button></div>
          <p class="small muted center">${esc(n)} only sees your yes if ${esc(n)} says yes too.</p>`
        : `<a class="btn primary" href="#/status/${id}">See status</a>`}`);
    $$('[data-time]').forEach((b) => (b.onclick = () => change({ time: b.dataset.time })));
    $$('[data-venue]').forEach((b) => (b.onclick = () => change({ venue: b.dataset.venue })));
    $$('[data-c]').forEach((b) => (b.onclick = async () => {
      $$('[data-c]').forEach((x) => (x.disabled = true)); setPage('Saving your answer…', true);
      try { await api('/api/decide', { talk: id, choice: b.dataset.c }); location.hash = `#/status/${id}`; } catch (e) { toast(e.message); draw(); }
    }));
  };
  async function change(body) {
    setPage('Updating the plan…', true);
    try { v = await api('/api/meetup', { talk: id, ...body }); } catch (e) { toast(e.message); }
    if (alive()) draw();
  }
  if (alive()) draw();
}

// ---------- Status after you answer ----------
async function pageStatus({ args: [id], alive }) {
  const load = async () => {
    const v = await api(`/api/talk?id=${id}`);
    if (!alive()) return;
    const n = v.person.name, st = v.decision.state, m = v.meetup || {};
    const copy = {
      undecided: ['Not answered yet', 'Look at the plan and decide when you’re ready.'],
      sent: ['You said yes', `${n} only finds out if it’s mutual. If it is, you’ll know right away. Either way, this pick wraps up tonight.`],
      mutual: ["It's mutual", `You and ${n} both said yes.`],
      closed: ['This pick closed', 'Picks close quietly at the end of the day. Nobody is told who said what. Your twin keeps looking.'],
      you_passed: ['Skipped', 'Nothing was shared. Your twin learns from this.'],
    }[st];
    setPage(copy[0]);
    render(`<div class="card center" style="padding:28px 16px">
        <div class="pair">${av(v.me, 64)}${av(v.person, 64)}</div>
        <h1 style="font-size:28px">${esc(copy[0])}</h1><p class="muted">${esc(copy[1])}</p>
</div>
      <div class="card"><p class="small" style="margin:0">${typeIcon[m.type] || '☕️'} ${esc(m.activity)} at <b>${esc(m.venue)}</b> · ${esc(m.time)}</p></div>
      ${st === 'mutual' ? `<a class="btn primary" href="#/chat/${id}">Message ${esc(n)}</a>` : ''}
      ${st === 'undecided' ? `<a class="btn primary" href="#/meet/${id}">See the plan</a>` : ''}`);
    if (st === 'sent') every(3000, load, alive); else stopTimer(); // quietly check for a mutual yes
  };
  await load();
}

// ---------- Chat with your match (after a mutual yes) ----------
async function pageChat({ args: [id], alive }) {
  let v = await api(`/api/chat?talk=${id}`);
  const n = v.person.name;
  if (v.decision.state !== 'mutual') {
    const closed = v.decision.state === 'closed';
    setPage(closed ? 'This chat has closed' : 'Chat opens after a mutual yes');
    render(`<div class="card center"><p>${closed ? 'This chat has closed.' : 'Chat opens once you both say yes.'}</p><a class="btn secondary" href="#/${closed ? 'matches' : `status/${id}`}">${closed ? 'Back to Matches' : 'See status'}</a></div>`);
    return;
  }
  let safety = false;
  const draw = (busy, draft = '') => {
    setPage(busy ? `${n} is typing…` : `Chatting with ${n}`, busy);
    const m = v.meetup || {};
    lastHTML = '';
    render(`<div class="card flex" style="padding:12px 14px">${av(v.person, 32)}<div class="grow small"><b>${esc(n)}</b><div class="muted">${typeIcon[m.type] || '☕️'} ${esc(m.venue)} · ${esc(m.time)}</div></div><a class="small" href="#/meet/${id}">Plan</a><a class="small" id="sf" href="javascript:void 0" style="margin-left:12px">Safety</a></div>
      ${safety ? `<div class="card"><b>Safety</b><p class="small muted">${esc(n)} isn’t told. The chat just closes, and you won’t be matched again. Report if something felt wrong:</p>
        <div class="chips">${Object.entries(v.report_reasons || {}).map(([k, label]) => `<button class="chip" data-report="${k}">${esc(label)}</button>`).join('')}</div>
        <button class="btn secondary" id="blk">Block without reporting</button></div>` : ''}
      <div class="thread">${v.person.bot ? `<div class="note">Demo: ${esc(n)} is played by the local model.</div>` : ''}
        ${v.messages.length ? v.messages.map((x) => `<div class="bubble ${x.mine ? 'me' : ''}">${esc(x.text)}</div>`).join('') : '<div class="note">Say hi when you feel like it.</div>'}
        ${busy ? typing() : ''}</div>
      <div class="chips">${(v.asks || []).slice(0, 2).map((a, i) => `<button class="chip" data-ask="${i}" ${busy ? 'disabled' : ''}>${esc(a)}</button>`).join('')}<button class="chip" id="op" ${busy ? 'disabled' : ''}>✨ Suggest an opener</button></div>
      <form class="composer" id="f"><input id="t" placeholder="Message ${esc(n)}" autocomplete="off" value="${esc(draft)}" ${busy ? 'disabled' : ''}><button class="send" ${busy ? 'disabled' : ''}>↑</button></form>`);
    if (safety) window.scrollTo(0, 0); else scrollEnd();  // the safety panel sits at the top
    if (busy) return;
    if (!safety) $('#t').focus();
    $('#f').onsubmit = async (e) => {
      e.preventDefault();
      const text = $('#t').value.trim(); if (!text) return;
      v.messages.push({ mine: true, text }); draw(true);
      try { v = await api('/api/chat', { talk: id, text }); } catch (err) { toast(err.message); v.messages.pop(); }
      if (alive()) draw(false);
    };
    $$('[data-ask]').forEach((b) => (b.onclick = () => draw(false, v.asks[+b.dataset.ask])));
    $('#op').onclick = async () => {
      setPage('Writing an opener idea…', true); $('#op').disabled = true;
      try { const { text } = await api('/api/opener', { talk: id }); if (alive()) draw(false, text); } catch (err) { toast(err.message); draw(false); }
    };
    $('#sf').onclick = () => { safety = !safety; draw(false); };
    const block = async (reason) => {
      try { await api('/api/block', { talk: id, reason }); toast(reason ? 'Reported and blocked' : 'Blocked'); location.hash = '#/matches'; } catch (err) { toast(err.message); }
    };
    $$('[data-report]').forEach((b) => (b.onclick = () => block(b.dataset.report)));
    if ($('#blk')) $('#blk').onclick = () => block(null);
  };
  draw(false);
  if (!v.person.bot) every(3000, async () => { if ($('#t') && $('#t').value) return; v = await api(`/api/chat?talk=${id}`); draw(false); }, alive);
}

// ---------- My AI (talk to your own twin) ----------
async function pageAI({ alive }) {
  let v = await api('/api/ai');
  const draw = (busy) => {
    setPage(busy ? 'Your twin is thinking…' : 'Ask why, get advice, or change your preferences', busy);
    const last = [...v.messages].reverse().find((m) => m.update);
    lastHTML = '';
    render(`<h1>My AI</h1><p class="sub">Your twin, talking just to you.</p>
      <div class="thread">${v.messages.map((m) => `<div class="bubble ${m.from === 'user' ? 'me' : ''}">${esc(m.text)}${m.update ? `<br><span class="update">${esc(m.update)}${m === last && m.update !== 'Undone' ? '<button id="undo">Undo</button>' : ''}</span>` : ''}</div>`).join('')}
        ${busy ? typing() : ''}</div>
      <div class="chips">${v.quick.map((q) => `<button class="chip" data-q="${esc(q)}" ${busy ? 'disabled' : ''}>${esc(q)}</button>`).join('')}</div>
      <form class="composer" id="f"><input id="t" placeholder="Message your twin" autocomplete="off" ${busy ? 'disabled' : ''}><button class="send" ${busy ? 'disabled' : ''}>↑</button></form>`);
    scrollEnd();
    if (busy) return;
    $('#t').focus();
    $('#f').onsubmit = (e) => { e.preventDefault(); send($('#t').value); };
    $$('[data-q]').forEach((b) => (b.onclick = () => send(b.dataset.q)));
    const u = $('#undo'); if (u) u.onclick = async () => { v = await api('/api/ai/undo', {}); toast('Undone'); draw(false); };
  };
  async function send(text) {
    if (!text.trim()) return;
    v.messages.push({ from: 'user', text }); draw(true);
    try { v = await api('/api/ai', { text }); } catch (e) { toast(e.message); v.messages.pop(); }
    if (alive()) draw(false);
  }
  if (alive()) draw(false);
}

// ---------- Matches ----------
async function pageMatches({ alive }) {
  const m = await api('/api/matches');
  if (!alive()) return;
  setPage(`${m.mutual.length} mutual` + (m.sent.length ? ` · ${m.sent.length} sent` : ''));
  const sub = (r) => (r.meetup ? `${typeIcon[r.meetup.type] || '☕️'} ${r.meetup.venue} · ${r.meetup.time}` : '');
  const past = { closed: 'Closed', you_passed: 'Skipped', mutual: 'Met' };
  const met = { yes: 'You met · you’d see them again', maybe: 'You met · taking your time' };
  render(`<h1>Matches</h1><p class="sub">People who said yes too.</p>
    ${m.mutual.length ? `<div class="list">${m.mutual.map((r) => `<div class="row">${av(r)}<div class="grow"><div class="title">${esc(r.name)}</div><div class="preview">${esc(met[r.checked_in] || sub(r))}</div></div>
      <a class="btn small secondary" href="#/chat/${r.talk}">Chat</a><a class="btn small secondary" href="#/checkin/${r.talk}">${r.checked_in ? 'Update' : 'We met'}</a></div>`).join('')}</div>`
      : '<div class="card center muted">No mutual matches yet.</div>'}
    ${m.sent.length ? `<h3>You said yes</h3><div class="list">${m.sent.map((r) => `<a class="row" href="#/status/${r.talk}">${av(r, 32)}<div class="grow"><div class="title">${esc(r.name)}</div><div class="preview">Only shared if it’s mutual</div></div></a>`).join('')}</div>` : ''}
    ${m.past.length ? `<h3>Past</h3><div class="list">${m.past.map((r) => `<div class="row">${av(r, 32)}<div class="grow title">${esc(r.name)}</div><span class="small muted">${esc(r.checked_in ? 'Checked in' : past[r.state] || r.state)}</span></div>`).join('')}</div>` : ''}`);
}

// ---------- Check-in after meeting ----------
async function pageCheckin({ args: [id], alive }) {
  const v = await api(`/api/talk?id=${id}`);
  if (!alive()) return;
  const n = v.person.name, prev = v.my_checkin || {};
  let comfort = prev.comfort || 3, again = prev.again || 'maybe', expect = prev.expect || null;
  const segOf = (sid, opts, cur) => `<div class="seg" id="${sid}">${opts.map(([val, label]) => `<button data-v="${val}" class="${String(val) === String(cur) ? 'on' : ''}">${label}</button>`).join('')}</div>`;
  setPage('Private check-in');
  render(`<h1>How did it feel?</h1><p class="sub">Private. ${esc(n)} never sees this, and your twin never brings it up with anyone.</p>
    <div class="card"><p><b>Comfort meeting ${esc(n)}</b></p>
      ${segOf('c', [1, 2, 3, 4, 5].map((i) => [i, i]), comfort)}
      <div class="flex small muted" style="justify-content:space-between;margin-top:-6px"><span>Uneasy</span><span>Very comfortable</span></div>
      <p><b>Compared to what you expected</b></p>
      ${segOf('e', [['same', 'As expected'], ['better', 'Better'], ['different', 'Different']], expect)}</div>
    <div class="card"><p><b>See ${esc(n)} again?</b></p>
      ${segOf('a', [['yes', 'Yes'], ['maybe', 'Maybe'], ['no', 'No']], again)}
      <textarea id="note" rows="2" placeholder="Anything your twin should know? (optional)" style="width:100%;border:0;background:var(--bg);border-radius:10px;padding:10px;font:15px var(--font)">${esc(prev.note || '')}</textarea></div>
    <button class="btn primary" id="go">Save</button>`);
  const seg = (sel, set) => $$(`${sel} button`).forEach((b) => (b.onclick = () => { $$(`${sel} button`).forEach((x) => x.classList.remove('on')); b.classList.add('on'); set(b.dataset.v); }));
  seg('#c', (x) => (comfort = +x)); seg('#e', (x) => (expect = x)); seg('#a', (x) => (again = x));
  $('#go').onclick = async () => {
    $('#go').disabled = true; setPage('Saving…', true);
    try {
      const r = await api('/api/checkin', { talk: id, comfort, again, expect, note: $('#note').value });
      if (r.again === 'no') {
        setPage('Saved privately');
        render(`<div class="card center" style="padding:28px 16px"><h1 style="font-size:28px">Thank you</h1><p class="muted">${esc(n)} won’t see this. Your twin learned:</p>
          ${r.learned.map((l) => `<div class="reason" style="text-align:left"><i class="ok">✓</i>${esc(l)}</div>`).join('')}</div>
          <a class="btn secondary" href="#/home">Back to Today</a>`);
        return;
      }
      // "Maybe" means "I need to know more": hand them what's still open, and keep the chat one tap away.
      const P = v.points || { diff: [], open: [] };
      const rows = [...P.diff.map((x) => pointRow('↔', 'warn', x.text, x.ask)), ...P.open.map((x) => pointRow('?', 'unk', x.text, x.ask))].slice(0, 3);
      const title = r.again === 'maybe' ? 'Take your time' : 'Glad it went well';
      setPage(`Saved privately · ${n} won’t see your answer`);
      render(`<h1>${title}</h1>
        ${rows.length ? `<div class="card"><b>${r.again === 'maybe' ? 'Still to find out' : 'Next time, you could ask'}</b>${rows.join('')}</div>` : ''}
        <a class="btn primary" href="#/chat/${id}">Message ${esc(n)}</a>
        <a class="btn secondary" href="#/matches">Back to Matches</a>`);
    } catch (e) { toast(e.message); $('#go').disabled = false; }
  };
}

// ---------- Me ----------
async function pageMe({ me, alive }) {
  if (!alive()) return;
  const p = me.prefs, s = me.settings;
  setPage('Your profile, twin and settings');
  render(`<div class="card center" style="padding-top:24px">${av({ color: me.color, name: p.name }, 96)}
      <h1 style="font-size:28px">${esc(p.name)}</h1><p class="muted">${esc(p.age)} · ${esc(p.location)}</p>
      <div class="flex small muted" style="margin:12px 0"><div class="meter" style="flex:1"><i style="width:${me.completeness}%"></i></div>Twin knows you ${me.completeness}%</div>
      ${me.more_questions ? '<a class="btn secondary" href="#/onboard">Teach your twin more</a>' : ''}</div>
    <div class="list"><a class="row" href="#/profile"><div class="grow">Edit profile</div></a><a class="row" href="#/setup"><div class="grow">What your twin shares</div></a>
      <a class="row" id="dl"><div class="grow">Download my data</div></a>
      ${UID === 'demo_alex' ? '<div class="row"><div class="grow muted">Delete my account</div><span class="small muted">Demo: use Reset</span></div>'
        : '<a class="row" id="del"><div class="grow">Delete my account</div></a>'}</div>
    <div class="card" id="delbox" hidden><p><b>Delete everything?</b></p>
      <p class="small muted">Your profile, twin chats, matches, messages and check-ins are deleted for good. Safety reports stay for review. This can’t be undone.</p>
      <div class="btn-row"><button class="btn secondary" id="delno">Cancel</button><button class="btn primary" id="delyes">Delete everything</button></div></div>
    <h3>Picks</h3>
    <div class="list"><div class="field"><label>Picks per day</label><div class="seg" style="margin:0;width:110px" id="dc">${[1, 2].map((x) => `<button data-v="${x}" class="${s.daily_count === x ? 'on' : ''}">${x}</button>`).join('')}</div></div>
      <div class="field"><label>Pause matching</label><label class="switch"><input type="checkbox" id="pause" ${s.paused ? 'checked' : ''}><span></span></label></div></div>
    <h3>Demo</h3>
    <div class="list"><a class="row" id="nd"><div class="grow">Simulate next day</div></a><a class="row" id="rr"><div class="grow">Re-run today's chats</div></a>
      <a class="row" id="sw"><div class="grow">Switch profile</div></a><a class="row" id="rs"><div class="grow" style="color:var(--red)">Reset demo data</div></a></div>`);
  const save = async (body) => { try { await api('/api/settings', body); toast('Saved'); } catch (e) { toast(e.message); } };
  $$('#dc button').forEach((b) => (b.onclick = () => { $$('#dc button').forEach((x) => x.classList.remove('on')); b.classList.add('on'); save({ daily_count: +b.dataset.v }); }));
  $('#pause').onchange = () => save({ paused: $('#pause').checked });
  $('#nd').onclick = async () => { await api('/api/nextday', {}); toast('It’s tomorrow'); location.hash = '#/home'; };
  $('#rr').onclick = async () => { try { await api('/api/run', { force: true }); location.hash = '#/home'; } catch (e) { toast(e.message); } };
  $('#sw').onclick = () => { setUid(null); location.hash = '#/start'; };
  $('#dl').onclick = async () => {
    try {
      const data = await api('/api/export');
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
      a.download = 'twin-dating-my-data.json'; a.click(); URL.revokeObjectURL(a.href);
      toast('Downloaded your data');
    } catch (e) { toast(e.message); }
  };
  if ($('#del')) {
    $('#del').onclick = () => { $('#delbox').hidden = false; $('#delbox').scrollIntoView({ behavior: 'smooth', block: 'center' }); };
    $('#delno').onclick = () => { $('#delbox').hidden = true; };
    $('#delyes').onclick = async () => {
      $('#delyes').disabled = true;
      try { await api('/api/delete', { confirm: 'delete' }); setUid(null); toast('Your account was deleted'); location.hash = '#/start'; }
      catch (e) { toast(e.message); $('#delyes').disabled = false; }
    };
  }
  $('#rs').onclick = async () => {
    if (!confirm('Reset all profiles, chats and picks in this prototype?')) return;
    await api('/api/reset', {}); setUid(null); location.hash = '#/start';
  };
}

route();
pollStatus();
