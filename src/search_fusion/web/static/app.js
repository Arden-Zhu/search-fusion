/* Search Fusion: the Vue page. All data comes from the Flask API under /api. */
const { createApp, reactive, ref, computed, watch, onMounted, onUnmounted } = Vue;

/* ---------- helpers ---------- */

const api = {
  async get(path) {
    const r = await fetch('/api' + path);
    if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
    return r.json();
  },
  async post(path, body) {
    const r = await fetch('/api' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(data.error || `${r.status} ${r.statusText}`), { status: r.status });
    return data;
  },
};

const COLOR = { Google: '#3b78e7', Bing: '#0c8a8a', Yahoo: '#6a2fb0', DuckDuckGo: '#d9622b' };
const LABEL = { in_results: 'Also in search results', not_in_results: 'Exists, not in search results', opens: 'Opens',
                not_found: 'Not found', unverified: "Couldn't verify", unchecked: 'Not checked yet' };
const short = name => (name || '').split(' ')[0];
const when = iso => iso ? new Date(iso).toLocaleString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
const day = iso => iso ? new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : '';
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

/* The answer text as segments: plain text, links, and the quoted sentence marked. */
function tokens(text) {
  const out = [];
  for (const m of text.matchAll(/\[\d+\]|[a-z0-9%]+/gi)) if (m[0][0] !== '[') out.push(m);
  return out;
}
function findQuote(text, quote) {
  const T = tokens(text), Q = tokens(quote || '').map(m => m[0].toLowerCase());
  for (let i = 0; Q.length && i + Q.length <= T.length; i++)
    if (Q.every((w, j) => T[i + j][0].toLowerCase() === w)) {
      const last = T[i + Q.length - 1];
      return [T[i].index, last.index + last[0].length];
    }
  return null;
}
function linkify(text, mark = false) {
  const parts = [], re = /https?:\/\/[^\s<>"'\])]+/g;
  let at = 0;
  for (const m of text.matchAll(re)) {
    const url = m[0].replace(/[.,;:!?*]+$/, '');
    if (m.index > at) parts.push({ text: text.slice(at, m.index), mark });
    parts.push({ text: url, href: url, mark });
    at = m.index + url.length;
  }
  if (at < text.length) parts.push({ text: text.slice(at), mark });
  return parts;
}
function readable(text) {  /* plain text: no Markdown bold or heading marks */
  return text.replace(/\*\*/g, '').replace(/^#{1,6}\s*/gm, '');
}

/* ---------- routing: #/home, #/progress/5, #/internet/5, #/ai/5, #/answer/12?q=..., #/history ---------- */

const route = reactive({ name: 'home', id: null, query: {} });
function readHash() {
  const [path, qs] = location.hash.replace(/^#\/?/, '').split('?');
  const parts = path.split('/').filter(Boolean);
  route.name = parts[0] || 'home';
  route.id = parts[1] ? Number(parts[1]) : null;
  route.query = Object.fromEntries(new URLSearchParams(qs || ''));
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', readHash);
readHash();
const go = path => { location.hash = '#/' + path; };

/* ---------- shared state: starting a search, dialogs, messages ---------- */

const store = reactive({
  dialog: null,      // {kind: 'start' | 'same' | 'paste', ...}
  message: '',       // shown under the search box
  busy: false,
});

/* The user opened a saved result: record it, then show it. */
async function openSaved(kind, searchId) {
  try { await api.post(`/searches/${searchId}/view`); } catch (e) { /* the page still opens */ }
  go(`${kind}/${searchId}`);
}

/* Search: check the term, ask about a saved one, confirm before Chrome is used, start. */
async function begin(text, kinds, askSame = true) {
  store.message = '';
  if (!kinds.internet && !kinds.ai) { store.message = 'Choose Internet search, AI search, or both.'; return; }
  const check = await api.get('/check?term=' + encodeURIComponent(text));
  if (check.problem) { store.message = check.problem; return; }
  if (askSame && check.saved) {
    store.dialog = { kind: 'same', term: check.term, kinds, saved: check.saved };
    return;
  }
  if (kinds.internet) store.dialog = { kind: 'start', term: check.term, kinds };
  else start(check.term, kinds);
}
async function start(term, kinds) {
  store.dialog = null;
  try {
    const r = await api.post('/searches', { term, internet: kinds.internet, ai: kinds.ai });
    go(`progress/${r.search_id}`);
  } catch (e) {
    store.message = e.message;
  }
}

/* ---------- small parts ---------- */

const Logo = {
  props: { small: Boolean },
  template: `<a class="logo" href="#/" :aria-label="'Search Fusion home'"><img src="/static/logo.svg" alt=""><span>Search <b>Fusion</b></span></a>`,
};

const SearchIcon = {
  template: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>`,
};

/* The header of every page but Home: name, search box (both kinds), History. */
const Bar = {
  components: { Logo, SearchIcon },
  props: { term: String },
  setup(props) {
    const text = ref(props.term || '');
    watch(() => props.term, t => { text.value = t || ''; });
    const submit = () => begin(text.value, { internet: true, ai: true });
    return { text, submit, store };
  },
  template: `
    <header class="bar">
      <Logo/>
      <form class="box" @submit.prevent="submit">
        <input v-model="text" aria-label="Search term" placeholder="Enter at least 5 meaningful words">
        <button type="submit" title="Search"><SearchIcon/></button>
      </form>
      <a href="#/history">History</a>
    </header>
    <div class="wrap" v-if="store.message" style="padding-bottom:0"><div class="alert alert-danger py-2 mt-3 mb-0 s">{{ store.message }}</div></div>`,
};

/* Internet and AI tabs: the same term's results of each kind. */
const Tabs = {
  props: { search: Object, kind: String },
  setup(props) {
    function show(kind) {
      if (kind === props.kind) return;
      const s = props.search, key = kind === 'internet' ? 'engine' : 'ai';
      const here = s.sources.some(x => x.kind === key && x.status === 'done');
      const latest = s.dates[key][0];
      go(`${kind}/${here || !latest ? s.search_id : latest.search_id}`);
    }
    return { show };
  },
  template: `<nav class="tabs"><a :class="{on: kind === 'internet'}" @click="show('internet')">Internet</a><a :class="{on: kind === 'ai'}" @click="show('ai')">AI</a></nav>`,
};

/* A search without results of this kind: show the term's latest search that has them instead. */
function moveToLatest(s, kind) {
  const key = kind === 'internet' ? 'engine' : 'ai';
  const latest = s.dates[key][0];
  if (s.sources.some(x => x.kind === key) || !latest) return false;
  history.replaceState(null, '', `#/${kind}/${latest.search_id}`);
  readHash();
  return true;
}

/* When this result was searched, a picker for earlier dates, and "Run Search Again" (only this kind). */
const DateLine = {
  props: { search: Object, kind: String },
  setup(props) {
    const key = computed(() => props.kind === 'internet' ? 'engine' : 'ai');
    const options = computed(() => {
      const list = [...props.search.dates[key.value]];
      if (!list.some(d => d.search_id === props.search.search_id)) list.unshift({ search_id: props.search.search_id, started_at: props.search.started_at });
      return list;
    });
    const isLatest = computed(() => !options.value.length || options.value[0].search_id === props.search.search_id);
    const pick = e => openSaved(props.kind, Number(e.target.value));
    const again = () => begin(props.search.term, { internet: props.kind === 'internet', ai: props.kind === 'ai' }, false);
    return { options, isLatest, pick, again, when, search: props.search };
  },
  template: `
    <span class="muted">Searched</span>
    <b class="when">{{ when(search.started_at) }}</b>
    <span v-if="!isLatest" class="older">older result</span>
    <select v-if="options.length > 1" class="form-select form-select-sm" :value="search.search_id" @change="pick" aria-label="See another date">
      <option v-for="(d, i) in options" :key="d.search_id" :value="d.search_id">{{ when(d.started_at) }}{{ i === 0 ? ' (latest)' : '' }}</option>
    </select>
    <button class="btn btn-outline-primary btn-sm" @click="again">Run Search Again</button>`,
};

/* A running search: say so, and link to its progress. */
const StillRunning = {
  props: { search: Object },
  template: `<div v-if="search && search.status === 'running'" class="alert alert-warning s">This search is still running. <a :href="'#/progress/' + search.search_id">View progress</a></div>`,
};

/* The last line of a result page. Not href="#": that would change the page. */
const BackToTop = {
  setup() { return { up: () => window.scrollTo({ top: 0, behavior: 'smooth' }) }; },
  template: `<div class="to-top s"><a role="button" @click="up">Back to top</a></div>`,
};

/* ---------- pages ---------- */

const Home = {
  components: { Logo, SearchIcon },
  setup() {
    const text = ref(''), internet = ref(true), ai = ref(true);
    const words = ref(null), recent = ref([]), running = ref(null), similar = ref([]);
    let timer, pause, asked = 0;
    watch(text, t => {
      clearTimeout(timer);
      clearTimeout(pause);
      const n = ++asked;  /* a slow answer to an older text must not replace a newer one */
      store.message = '';
      if (!t.trim()) { words.value = null; similar.value = []; return; }
      timer = setTimeout(async () => { const r = await api.get('/check?term=' + encodeURIComponent(t)); if (n === asked) words.value = r.words; }, 300);
      pause = setTimeout(async () => { const r = await api.get('/similar?term=' + encodeURIComponent(t)); if (n === asked) similar.value = r; }, 500);
    });
    /* the words of a past term that the typed text does not have are marked */
    function marked(term) {
      const mine = new Set((text.value.toLowerCase().match(/[a-z0-9'-]+/g) || []));
      return term.split(' ').map(w => ({ w, diff: !mine.has(w.toLowerCase().replace(/[^a-z0-9'-]/g, '')) }));
    }
    const latest = r => [r.engine, r.ai].filter(Boolean).map(x => x.started_at).sort().pop();
    const submit = () => begin(text.value, { internet: internet.value, ai: ai.value });
    onMounted(async () => {
      store.message = '';
      running.value = await api.get('/running');
      recent.value = (await api.get('/history')).slice(0, 5);
    });
    const open = r => r.engine ? openSaved('internet', r.engine.search_id) : openSaved('ai', r.ai.search_id);
    return { text, internet, ai, words, recent, running, similar, marked, latest, submit, open, store, openSaved, day };
  },
  template: `
    <div class="home">
      <div class="top"><a href="#/history">History</a></div>
      <div class="mid">
        <h1 class="mb-4"><Logo/></h1>
        <div v-if="running" class="alert alert-warning text-start s">A search is running: {{ running.term }}. <a :href="'#/progress/' + running.search_id">View progress</a></div>
        <form class="box" @submit.prevent="submit">
          <SearchIcon/>
          <input v-model="text" aria-label="Search term" placeholder="Enter at least 5 meaningful words" autofocus>
        </form>
        <div class="hint" :class="{bad: store.message}">
          {{ store.message || (words === null ? 'Fillers and AND / OR / NOT do not count. Quotes and other punctuation are removed.' : words + ' meaningful words') }}
        </div>
        <div class="options">
          <label class="opt"><input type="checkbox" v-model="internet"> Internet search</label>
          <label class="opt"><input type="checkbox" v-model="ai"> AI search</label>
          <button class="btn btn-primary px-4" @click="submit">Search</button>
        </div>
        <div class="similar text-start" v-if="similar.length">
          <div class="head">Similar past searches. Click one to see its saved results, without a new search.</div>
          <div class="one" v-for="r in similar" :key="r.term_id">
            <a @click="open(r)"><template v-for="(x, i) in marked(r.term)" :key="i"><mark v-if="x.diff">{{ x.w }}</mark><template v-else>{{ x.w }}</template>{{ ' ' }}</template></a>
            <span class="muted s">{{ day(latest(r)) }}</span>
            <span><a v-if="r.engine" class="tag" @click="openSaved('internet', r.engine.search_id)">Internet</a><a v-if="r.ai" class="tag" @click="openSaved('ai', r.ai.search_id)">AI</a></span>
          </div>
        </div>
        <div class="text-start" style="margin-top:44px" v-if="recent.length">
          <b>Recent searches</b>
          <div class="item" v-for="r in recent" :key="r.term_id">
            <a @click="open(r)">{{ r.term }}</a>
            <span>
              <a v-if="r.engine" class="tag" @click="openSaved('internet', r.engine.search_id)">Internet</a>
              <a v-if="r.ai" class="tag" @click="openSaved('ai', r.ai.search_id)">AI</a>
            </span>
            <span class="muted s">{{ day(r.latest) }}</span>
          </div>
        </div>
      </div>
    </div>`,
};

const Progress = {
  components: { Bar },
  setup() {
    const s = ref(null), now = ref(Date.now());
    let timer;
    async function poll() {
      s.value = await api.get(`/searches/${route.id}`);
      now.value = Date.now();
      if (s.value.status !== 'running') {
        clearInterval(timer);
        const engines = s.value.sources.some(x => x.kind === 'engine');
        go(`${engines ? 'internet' : 'ai'}/${s.value.search_id}`);
      }
    }
    onMounted(() => { poll(); timer = setInterval(poll, 1000); });
    onUnmounted(() => clearInterval(timer));
    const engines = computed(() => s.value ? s.value.sources.filter(x => x.kind === 'engine') : []);
    const ais = computed(() => s.value ? s.value.sources.filter(x => x.kind === 'ai') : []);
    const chromeBusy = computed(() => engines.value.some(x => ['google', 'yahoo'].includes(x.name) && ['waiting', 'running'].includes(x.status)));
    const usesChrome = computed(() => engines.value.some(x => ['google', 'yahoo'].includes(x.name)));
    const minutes = computed(() => s.value ? Math.max(0, Math.floor((now.value - new Date(s.value.started_at)) / 60000)) : 0);
    const icon = st => ({ done: '✓', running: '●', failed: '✗' }[st] || '○');
    const text = x => x.status === 'failed' ? (x.error || 'Failed') : (x.status === 'waiting' ? (x.progress || 'Waiting') : (x.progress || ''));
    return { s, engines, ais, chromeBusy, usesChrome, minutes, icon, text, short };
  },
  template: `
    <Bar :term="s && s.term"/>
    <div class="wrap" v-if="s">
      <h2 class="sec" style="margin-top:28px">Search is running</h2>
      <div>{{ s.term }} <span class="muted s">{{ minutes }} min</span></div>
      <div v-if="usesChrome" class="alert mt-3" :class="chromeBusy ? 'alert-warning' : 'alert-success'">
        {{ chromeBusy ? 'Do not use the mouse, keyboard or clipboard. The program is using Chrome for Google and Yahoo.' : 'Google and Yahoo are finished. You can use the computer again.' }}
      </div>
      <div class="cols">
        <div v-if="engines.length"><h3>Internet search</h3>
          <div class="steps">
            <div v-for="x in engines" :key="x.name" :class="x.status"><span class="ic">{{ icon(x.status) }}</span><b>{{ x.display_name }}</b><span class="msg">{{ text(x) }}</span></div>
            <div v-if="s.steps.clean" :class="s.steps.clean.status"><span class="ic">{{ icon(s.steps.clean.status) }}</span><b>Ads and duplicates</b><span>{{ s.steps.clean.progress }}</span></div>
          </div>
        </div>
        <div v-if="ais.length"><h3>AI search</h3>
          <div class="steps">
            <div v-for="x in ais" :key="x.name" :class="x.status"><span class="ic">{{ icon(x.status) }}</span><b>{{ short(x.display_name) }}</b><span class="msg">{{ text(x) }}</span></div>
            <div v-if="s.steps.summary" :class="s.steps.summary.status"><span class="ic">{{ icon(s.steps.summary.status) }}</span><b>Summary</b><span class="msg">{{ s.steps.summary.progress }}</span></div>
            <div v-if="s.steps.citations" :class="s.steps.citations.status"><span class="ic">{{ icon(s.steps.citations.status) }}</span><b>Citation check</b><span class="msg">{{ s.steps.citations.progress }}</span></div>
          </div>
        </div>
      </div>
      <p class="muted s mt-3">The results open when everything is finished. You can close this page: the search goes on.</p>
    </div>`,
};

const Internet = {
  components: { Bar, Tabs, DateLine, StillRunning, BackToTop },
  setup() {
    const s = ref(null), d = ref(null), engine = ref('All'), all = ref(false);
    async function load() {
      s.value = await api.get(`/searches/${route.id}`);
      if (moveToLatest(s.value, 'internet')) return;
      d.value = s.value.sources.some(x => x.kind === 'engine') ? await api.get(`/searches/${route.id}/internet`) : null;
      engine.value = 'All';
    }
    watch(engine, () => { all.value = false; });
    watch(() => route.id, () => route.name === 'internet' && load());
    onMounted(load);
    const chips = computed(() => d.value ? [{ name: 'All', urls: d.value.urls.length }, ...d.value.engines.filter(e => e.status === 'done')] : []);
    const shown = computed(() => {
      if (!d.value) return [];
      if (engine.value === 'All') return d.value.urls.map((u, i) => ({ ...u, n: i + 1 }));
      return d.value.urls.filter(u => u.ranks[engine.value]).map(u => ({ ...u, n: u.ranks[engine.value] })).sort((a, b) => a.n - b.n);
    });
    /* the first 50 (a parameter) at first; "Show all" shows the rest */
    const visible = computed(() => all.value || !d.value ? shown.value : shown.value.slice(0, d.value.first));
    const failed = computed(() => d.value ? d.value.engines.filter(e => e.status === 'failed') : []);
    const working = computed(() => d.value ? d.value.engines.filter(e => e.status === 'done').length : 0);
    const startNow = () => begin(s.value.term, { internet: true, ai: false }, false);
    const goCompare = () => go('compare/' + s.value.search_id);
    return { s, d, engine, all, chips, shown, visible, failed, working, startNow, goCompare, COLOR, plural };
  },
  template: `
    <Bar :term="s && s.term"/>
    <template v-if="s">
      <Tabs :search="s" kind="internet"/>
      <div class="wrap">
        <StillRunning :search="s"/>
        <template v-if="d">
          <div class="line s">
            <span><b>{{ plural(d.urls.length, 'URL') }}</b> from {{ plural(working, 'engine') }} <span class="muted">({{ d.raw }} raw results, {{ d.ads }} ads and {{ d.duplicates }} duplicates removed)</span></span>
            <a class="cmp-link" @click="goCompare">Engine comparison</a>
            <span class="sp"></span><DateLine :search="s" kind="internet"/>
          </div>
          <div v-for="e in failed" :key="e.name" class="alert alert-danger py-2 s"><b>{{ e.name }} failed:</b> {{ e.error }}</div>
          <div class="chips">
            <button v-for="c in chips" :key="c.name" :class="{on: engine === c.name}" @click="engine = c.name">{{ c.name }} {{ c.urls }}</button>
          </div>
          <div class="res" v-for="u in visible" :key="u.url">
            <span class="n">{{ u.n }}</span>
            <div>
              <h3><a :href="u.url" target="_blank" rel="noopener">{{ u.title || u.url }}</a></h3>
              <div class="u">{{ u.url }}</div>
              <p v-if="u.snippet">{{ u.snippet }}</p>
              <span v-for="(rank, name) in u.ranks" :key="name" class="tag"><span class="dot" :style="{background: COLOR[name]}"></span>{{ name }} #{{ rank }}</span>
            </div>
          </div>
          <div v-if="visible.length < shown.length" class="more">
            <span class="muted s">Showing {{ visible.length }} of {{ shown.length }} URLs</span>
            <button class="btn btn-primary" @click="all = true">Show all {{ shown.length }} URLs</button>
          </div>
          <BackToTop/>
        </template>
        <div v-else class="mt-4">
          <p>No Internet search for this term yet.</p>
          <button class="btn btn-primary" @click="startNow">Start the Internet search</button>
        </div>
      </div>
    </template>`,
};

/* Engine comparison: what each engine contributed to one Internet search, and how they overlap. */
const Compare = {
  components: { Bar, StillRunning, BackToTop },
  setup() {
    const s = ref(null), d = ref(null);
    async function load() {
      s.value = await api.get(`/searches/${route.id}`);
      d.value = await api.get(`/searches/${route.id}/contribution`).catch(() => null);
    }
    watch(() => route.id, () => route.name === 'compare' && load());
    onMounted(load);
    const maxLinks = computed(() => d.value ? Math.max(1, ...d.value.engines.map(e => e.links)) : 1);
    const seg = (v) => (v / maxLinks.value * 100).toFixed(2) + '%';
    const pct = v => (v * 100).toFixed(1) + '%';
    const heat = c => c && c.jaccard != null ? { background: `rgba(11,92,173,${(0.08 + 0.92 * c.jaccard).toFixed(3)})`, color: c.jaccard > 0.45 ? '#fff' : 'inherit' } : {};
    const back = () => go('internet/' + s.value.search_id);
    return { s, d, maxLinks, seg, pct, heat, back, COLOR };
  },
  template: `
    <Bar :term="s && s.term"/>
    <template v-if="s">
      <nav class="tabs"><a @click="back">Internet</a><a class="on">Engine comparison</a></nav>
      <div class="wrap">
        <StillRunning :search="s"/>
        <template v-if="d">
          <div class="line s">
            <span><b>{{ d.total_urls }} distinct URLs</b> across {{ d.order.length }} engines, on {{ d.total_sites }} sites</span>
            <span class="sp"></span><a @click="back">Back to results</a>
          </div>

          <h2 class="sec mt-0">What each engine contributed</h2>
          <p class="s muted mb-2">Every result link each engine returned, split into the distinct URLs that were kept, the within-engine duplicates, and the ads. Bar width is the number of links.</p>
          <div class="bars">
            <div class="brow" v-for="e in d.engines" :key="e.engine">
              <span class="bname">{{ e.engine }}</span>
              <span class="btrack">
                <span class="bseg kept" :style="{width: seg(e.distinct)}">{{ e.distinct }}</span>
                <span class="bseg dup" v-if="e.duplicates" :style="{width: seg(e.duplicates)}">{{ e.duplicates }}</span>
                <span class="bseg ad" v-if="e.ads" :style="{width: seg(e.ads)}">{{ e.ads }}</span>
              </span>
              <span class="btot">{{ e.links }}</span>
            </div>
          </div>
          <div class="blegend s muted"><span><i class="sw kept"></i>Distinct (kept)</span><span><i class="sw dup"></i>Within-engine duplicates</span><span><i class="sw ad"></i>Ads</span></div>

          <div class="table-responsive">
            <table class="table contrib">
              <thead><tr><th>Engine</th><th>Links</th><th>Distinct URLs</th><th>Only this engine</th><th>Share of all URLs</th><th>Sites</th><th>Only-this-engine sites</th><th>Ad share</th></tr></thead>
              <tbody><tr v-for="e in d.engines" :key="e.engine">
                <td><span class="dot" :style="{background: COLOR[e.engine]}"></span>{{ e.engine }}</td>
                <td>{{ e.links }}</td><td>{{ e.distinct }}</td><td>{{ e.only }}</td><td>{{ pct(e.share) }}</td>
                <td>{{ e.sites }}</td><td>{{ e.only_sites }}</td><td>{{ pct(e.ad_share) }}</td>
              </tr></tbody>
            </table>
          </div>

          <h2 class="sec">Overlap between engines</h2>
          <p class="s muted mb-3">Jaccard similarity: shared / combined. Darker is more overlap; each cell shows the value and the shared count. The same page rarely appears twice, but the same site often does.</p>
          <div class="matrices">
            <div v-for="m in [{t:'Same page (URL)', k:'page_overlap'}, {t:'Same site (domain)', k:'site_overlap'}]" :key="m.k">
              <h3 class="mx-title">{{ m.t }}</h3>
              <div class="table-responsive">
                <table class="table overlap">
                  <thead><tr><th></th><th v-for="n in d.order" :key="n">{{ n }}</th></tr></thead>
                  <tbody>
                    <tr v-for="(a, i) in d.order" :key="a">
                      <th>{{ a }}</th>
                      <td v-for="(b, j) in d.order" :key="b" :class="{diag: i === j}" :style="heat(d[m.k][i][j])">
                        <template v-if="d[m.k][i][j].jaccard === null">{{ d[m.k][i][j].count }}</template>
                        <template v-else><b>{{ d[m.k][i][j].jaccard.toFixed(2) }}</b><div class="shared">{{ d[m.k][i][j].shared }} shared</div></template>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
          <BackToTop/>
        </template>
        <div v-else class="mt-4">
          <p>No Internet search for this term to compare.</p>
          <a @click="back">Back to results</a>
        </div>
      </div>
    </template>`,
};

const Ai = {
  components: { Bar, Tabs, DateLine, StillRunning, BackToTop },
  setup() {
    const s = ref(null), d = ref(null), pop = ref(null), working = ref(''), cites = ref(null), showAll = ref(false);
    async function load() {
      s.value = await api.get(`/searches/${route.id}`);
      if (moveToLatest(s.value, 'ai')) return;
      const has = s.value.sources.some(x => x.kind === 'ai');
      d.value = has ? await api.get(`/searches/${route.id}/ai`) : null;
      cites.value = has ? await api.get(`/searches/${route.id}/citations`) : null;
    }
    const citedBy = u => u.cited_by.map(c => short(c.ai) + (c.api ? '' : ' (text only)')).join(', ');
    const ranks = u => Object.entries(u.ranks).map(([e, n]) => `${e} #${n}`).join(', ') || '-';
    const note = u => u.same_site ? 'same site found' : (['not_found', 'unverified'].includes(u.label) ? u.note : '');
    const startInternet = () => begin(s.value.term, { internet: true, ai: false }, false);
    watch(() => route.id, () => route.name === 'ai' && load());
    onMounted(load);
    const answered = computed(() => d.value ? d.value.answers.filter(a => a.answer_id) : []);
    const missing = computed(() => d.value ? d.value.answers.filter(a => !a.answer_id) : []);
    const columns = computed(() => answered.value.filter(a => a.single_summary));
    const diffs = computed(() => d.value ? d.value.claims.filter(c => c.class === 'disagreement') : []);
    const summaryFailed = computed(() => d.value && d.value.error && d.value.error.startsWith('Summary failed'));
    const name = c => ({ disagreement: 'Disagreement', agreement: missing.value.length ? 'All answers agree' : 'Agreement', partly: 'Partly mentioned' }[c]);
    function showQuote(e, claim, ai) {
      const p = claim.positions[ai.display_name], r = e.target.getBoundingClientRect();
      pop.value = { ...p, ai, top: r.bottom + window.scrollY + 6, left: Math.max(12, Math.min(r.left + window.scrollX - 40, window.innerWidth - 400)) };
      e.stopPropagation();
    }
    const closePop = () => { pop.value = null; };
    onMounted(() => document.addEventListener('click', closePop));
    onUnmounted(() => document.removeEventListener('click', closePop));
    const paste = a => { store.dialog = { kind: 'paste', ai: a, prompt: s.value.prompt, text: '', error: '', after: x => { d.value = x; } }; };
    async function redo() {
      working.value = 'Making the summary again. This takes about 20 seconds.';
      try { d.value = await api.post(`/searches/${route.id}/summary`); } finally { working.value = ''; }
    }
    const startNow = () => begin(s.value.term, { internet: false, ai: true }, false);
    return { s, d, pop, working, answered, missing, columns, diffs, summaryFailed, name, showQuote, paste, redo, startNow, short, encodeURIComponent,
             cites, showAll, citedBy, ranks, note, startInternet, LABEL, when, day };
  },
  template: `
    <Bar :term="s && s.term"/>
    <template v-if="s">
      <Tabs :search="s" kind="ai"/>
      <div class="wrap">
        <StillRunning :search="s"/>
        <template v-if="d">
          <div class="line s"><span><b>{{ answered.length }} of {{ d.answers.length }} AI answers</b></span><span class="sp"></span><DateLine :search="s" kind="ai"/></div>
          <div v-for="a in missing" :key="a.name" class="alert alert-danger py-2 s">
            <b>{{ a.display_name }}: no answer.</b> {{ a.error }}
            <button class="btn btn-outline-danger btn-sm ms-2" @click="paste(a)">Paste an answer</button>
          </div>
          <div v-if="summaryFailed" class="alert alert-danger py-2 s">{{ d.error }} <button class="btn btn-outline-danger btn-sm ms-2" @click="redo">Run the summary again</button></div>
          <div v-if="working" class="alert alert-info py-2 s">{{ working }}</div>

          <div class="s full" v-if="answered.length">Full answer of each AI:
            <a v-for="a in answered" :key="a.answer_id" class="tag" :href="'#/answer/' + a.answer_id">{{ short(a.display_name) }}</a></div>
          <div class="card2" v-if="d.summary">
            <h2 class="sec mt-0">Summary</h2>
            <p class="mb-0">{{ d.summary.overall_summary }}</p>
          </div>
          <div class="card2" v-else-if="!summaryFailed && s.status !== 'running'">
            <p class="mb-0">{{ answered.length < 2 ? 'Fewer than 2 answers: no summary. The answers are shown below.' : 'No summary yet.' }}</p>
          </div>

          <div class="card2 diff" v-if="diffs.length">
            <b>{{ diffs.length }} {{ diffs.length === 1 ? 'disagreement' : 'disagreements' }}</b>
            <div v-for="c in diffs" :key="c.no" class="mt-2">{{ c.text }}<br>
              <span v-for="a in columns" :key="a.answer_id" class="tag">{{ short(a.display_name) }}
                <button v-if="c.positions[a.display_name]" class="mark" :class="[c.positions[a.display_name].stance === 'support' ? 'yes' : 'no', {nf: !c.positions[a.display_name].quote_found}]" @click="showQuote($event, c, a)">{{ c.positions[a.display_name].stance === 'support' ? '✓' : '✗' }}</button>
                <span v-else class="muted">-</span>
              </span>
            </div>
          </div>

          <h2 class="sec">Summary of each AI</h2>
          <div class="grid">
            <div class="card2" v-for="a in d.answers" :key="a.name" :class="{muted: !a.answer_id}">
              <b>{{ a.display_name }}</b>
              <p class="mt-2" v-if="a.answer_id">{{ a.single_summary || 'No summary yet.' }}</p>
              <p class="mt-2" v-else>No answer</p>
              <a v-if="a.answer_id" class="s" :href="'#/answer/' + a.answer_id">View full answer</a>
            </div>
          </div>

          <template v-if="d.claims.length">
            <h2 class="sec">Agreement and disagreement</h2>
            <div class="table-responsive">
              <table class="table claims">
                <thead><tr><th></th><th>Claim</th><th v-for="a in columns" :key="a.answer_id" class="c">{{ short(a.display_name) }}</th></tr></thead>
                <tbody><tr v-for="c in d.claims" :key="c.no">
                  <td class="cls" :class="c.class">{{ name(c.class) }}</td><td>{{ c.text }}</td>
                  <td v-for="a in columns" :key="a.answer_id" class="c">
                    <button v-if="c.positions[a.display_name]" class="mark" :class="[c.positions[a.display_name].stance === 'support' ? 'yes' : 'no', {nf: !c.positions[a.display_name].quote_found}]"
                      :aria-label="short(a.display_name) + ' ' + c.positions[a.display_name].stance" @click="showQuote($event, c, a)">{{ c.positions[a.display_name].stance === 'support' ? '✓' : '✗' }}</button>
                    <span v-else class="muted">-</span>
                  </td>
                </tr></tbody>
              </table>
            </div>
            <p class="muted s">Click a mark to see the sentence. - : not mentioned. <span class="nf">Yellow</span>: the quote was not found in the answer, so it is not counted.
              Agreement does not mean a claim is correct. ChatGPT and Copilot both use OpenAI models here.<span v-if="missing.length"> Missing: {{ missing.map(a => short(a.display_name)).join(', ') }}.</span></p>
          </template>

          <template v-if="cites && cites.urls.length">
            <h2 class="sec">Citation check</h2>
            <div class="table-responsive">
              <table class="table">
                <thead><tr><th>AI</th><th>Sources</th>
                  <template v-if="cites.compared_with"><th>{{ LABEL.in_results }}</th><th>{{ LABEL.not_in_results }}</th></template><th v-else>{{ LABEL.opens }}</th>
                  <th>{{ LABEL.not_found }}</th><th>{{ LABEL.unverified }}</th></tr></thead>
                <tbody><tr v-for="r in cites.per_ai" :key="r.ai"><td>{{ short(r.ai) }}</td><td>{{ r.sources }}</td>
                  <template v-if="cites.compared_with"><td>{{ r.in_results || 0 }}</td><td>{{ r.not_in_results || 0 }}</td></template><td v-else>{{ r.opens || 0 }}</td>
                  <td>{{ r.not_found || 0 }}</td><td>{{ r.unverified || 0 }}</td></tr></tbody>
              </table>
            </div>
            <div class="s legend">
              <p v-if="cites.compared_with"><span class="st in_results">{{ LABEL.in_results }}</span>The page opens, and the Internet search found the same page.</p>
              <p v-if="cites.compared_with"><span class="st not_in_results">{{ LABEL.not_in_results }}</span>The page opens, but the Internet search did not find it.</p>
              <p v-else><span class="st opens">{{ LABEL.opens }}</span>The page opens. There is no Internet search to compare with.</p>
              <p><span class="st not_found">{{ LABEL.not_found }}</span>The page or the website does not exist: HTTP 404 or 410, or no such domain. The AI may have made it up, or the page was deleted.</p>
              <p><span class="st unverified">{{ LABEL.unverified }}</span>The website did not let the program check: HTTP 403 or 406, too many requests, a server error, a timeout, or a jump to its home page. The page may still exist.</p>
            </div>
            <div v-if="!cites.compared_with" class="alert alert-info py-2 s mt-2">No Internet search for this term yet, so only whether each page opens is shown.
              <button class="btn btn-outline-primary btn-sm ms-2" @click="startInternet">Start the Internet search</button></div>
            <div class="urls-line">
              <button class="btn btn-sm btn-primary" @click="showAll = !showAll">{{ showAll ? 'Hide the URLs' : 'Show every URL' }}</button>
              <span class="muted s"><template v-if="cites.compared_with">Compared with the Internet search of {{ when(cites.compared_with.started_at) }}.</template>
              Gemini's URLs were written on request: they may come from a search or from memory.</span>
            </div>
            <div class="table-responsive" v-if="showAll">
              <table class="table">
                <thead><tr><th>Title</th><th>Cited by</th><th>Status</th><th>In search engines</th><th>Checked</th></tr></thead>
                <tbody><tr v-for="u in cites.urls" :key="u.url">
                  <td style="min-width:260px"><a :href="u.url" target="_blank" rel="noopener">{{ u.title || '(no title)' }}</a><div class="u">{{ u.url }}</div></td>
                  <td>{{ citedBy(u) }}</td>
                  <td><span class="st" :class="u.label">{{ LABEL[u.label] }}</span><div class="s muted" v-if="note(u)">{{ note(u) }}</div></td>
                  <td>{{ ranks(u) }}</td>
                  <td class="s">{{ day(u.checked_at) || '-' }}</td>
                </tr></tbody>
              </table>
            </div>
          </template>
          <BackToTop/>
        </template>
        <div v-else class="mt-4">
          <p>No AI search for this term yet.</p>
          <button class="btn btn-primary" @click="startNow">Start the AI search</button>
        </div>
      </div>
      <div v-if="pop" class="pop" :style="{top: pop.top + 'px', left: pop.left + 'px'}" @click.stop>
        <b>{{ short(pop.ai.display_name) }} {{ pop.stance === 'support' ? 'supports' : 'contradicts' }} this</b>
        <p class="my-2"><span v-if="!pop.quote_found" class="nf">Not found in the answer</span> "{{ pop.quote }}"</p>
        <a :href="'#/answer/' + pop.answer_id + '?q=' + encodeURIComponent(pop.quote)">Show in the full answer</a>
      </div>
    </template>`,
};

const AnswerPage = {
  components: { Bar },
  setup() {
    const a = ref(null);
    async function load() { a.value = await api.get(`/answers/${route.id}`); }
    watch(() => [route.id, route.query.q], () => route.name === 'answer' && load());
    onMounted(load);
    const parts = computed(() => {
      if (!a.value) return [];
      const text = readable(a.value.text), at = route.query.q ? findQuote(text, route.query.q) : null;
      if (!at) return linkify(text);
      return [...linkify(text.slice(0, at[0])), ...linkify(text.slice(at[0], at[1]), true), ...linkify(text.slice(at[1]))];
    });
    watch(parts, () => setTimeout(() => { const m = document.querySelector('.ans mark'); if (m) m.scrollIntoView({ block: 'center' }); }, 50));
    const method = m => ({ api: 'API', web: 'web page, not signed in', manual: 'pasted by the user' }[m] || m);
    return { a, parts, method, short, when };
  },
  template: `
    <Bar/>
    <template v-if="a">
      <nav class="tabs"><a v-for="o in a.others" :key="o.answer_id" :class="{on: o.answer_id === a.answer_id}" :href="'#/answer/' + o.answer_id">{{ short(o.display_name) }}</a></nav>
      <div class="wrap">
        <p class="line s"><a :href="'#/ai/' + a.search_id">Back to the summary</a><span class="sp"></span>
          <span class="muted">{{ a.display_name }}, {{ method(a.method) }}<template v-if="a.model">, {{ a.model }}</template>, {{ when(a.created_at) }}</span></p>
        <div class="ans"><template v-for="(p, i) in parts" :key="i"><mark v-if="p.mark && !p.href">{{ p.text }}</mark><a v-else-if="p.href" :href="p.href" target="_blank" rel="noopener"><mark v-if="p.mark">{{ p.text }}</mark><template v-else>{{ p.text }}</template></a><template v-else>{{ p.text }}</template></template></div>
      </div>
    </template>`,
};

const History = {
  components: { Bar },
  setup() {
    const tab = ref('saved'), saved = ref([]), log = ref([]);
    onMounted(async () => { saved.value = await api.get('/history'); log.value = await api.get('/activity'); });
    const kinds = k => (k || '').replace('engine', 'Internet').replace('ai', 'AI').split(', ').sort((a, b) => b.localeCompare(a)).join(' and ');
    const action = a => a === 'new_search' ? 'New search' : 'View result';
    return { tab, saved, log, kinds, action, openSaved, when, plural };
  },
  template: `
    <Bar/>
    <nav class="tabs"><a :class="{on: tab === 'saved'}" @click="tab = 'saved'">Saved searches</a><a :class="{on: tab === 'log'}" @click="tab = 'log'">Activity</a></nav>
    <div class="wrap">
      <div class="table-responsive mt-3" v-if="tab === 'saved'">
        <table class="table">
          <thead><tr><th>Search term</th><th>Internet search</th><th>AI search</th></tr></thead>
          <tbody><tr v-for="t in saved" :key="t.term_id">
            <td>{{ t.term }}</td>
            <td><a v-if="t.engine" @click="openSaved('internet', t.engine.search_id)">{{ when(t.engine.started_at) }}, {{ plural(t.engine.urls, 'URL') }}</a><span v-else class="muted">-</span>
              <div v-if="t.engine_count > 1" class="muted s">{{ t.engine_count }} searches</div></td>
            <td><a v-if="t.ai" @click="openSaved('ai', t.ai.search_id)">{{ when(t.ai.started_at) }}, {{ plural(t.ai.answers, 'answer') }}</a><span v-else class="muted">-</span>
              <div v-if="t.ai_count > 1" class="muted s">{{ t.ai_count }} searches</div></td>
          </tr></tbody>
        </table>
        <p v-if="!saved.length" class="muted">No saved searches yet.</p>
      </div>
      <div class="table-responsive mt-3" v-else>
        <table class="table">
          <thead><tr><th>Time</th><th>Action</th><th>Search term</th><th>Type</th></tr></thead>
          <tbody><tr v-for="r in log" :key="r.history_id"><td>{{ when(r.occurred_at) }}</td><td>{{ action(r.action) }}</td><td>{{ r.term }}</td><td>{{ kinds(r.kinds) }}</td></tr></tbody>
        </table>
      </div>
    </div>`,
};

/* ---------- dialogs ---------- */

const Dialogs = {
  setup() {
    const d = computed(() => store.dialog);
    const close = () => { store.dialog = null; };
    function view() {
      const x = store.dialog;
      store.dialog = null;
      openSaved(x.kinds.internet ? 'internet' : 'ai', x.saved.search_id);
    }
    function again() {
      const x = store.dialog;
      if (x.kinds.internet) store.dialog = { kind: 'start', term: x.term, kinds: x.kinds };
      else start(x.term, x.kinds);
    }
    async function save() {
      const x = store.dialog;
      x.error = '';
      x.busy = true;
      try {
        const result = await api.post(`/searches/${route.id}/answers`, { ai: x.ai.name, text: x.text });
        x.after(result);
        store.dialog = null;
      } catch (e) {
        x.error = e.message;
      } finally {
        x.busy = false;
      }
    }
    const copy = () => navigator.clipboard && navigator.clipboard.writeText(store.dialog.prompt);
    return { d, close, view, again, save, copy, start, when };
  },
  template: `
    <div v-if="d" class="dlg-back" @click.self="close">
      <div class="dlg" role="dialog" aria-modal="true">
        <template v-if="d.kind === 'same'">
          <h3>You searched this before</h3>
          <p>There are saved results from {{ when(d.saved.started_at) }}. A new search adds new results, and the old ones are kept.</p>
          <div class="btns"><button class="btn btn-light" @click="close">Cancel</button><button class="btn btn-outline-primary" @click="again">Search again</button><button class="btn btn-primary" @click="view">View saved results</button></div>
        </template>
        <template v-else-if="d.kind === 'start'">
          <h3>Start the search?</h3>
          <p>It takes about 11 minutes. Google and Yahoo run first in your Chrome, for about 8 minutes. Until this page says so, <b>do not use the mouse, keyboard or clipboard</b>.</p>
          <div class="btns"><button class="btn btn-light" @click="close">Cancel</button><button class="btn btn-primary" @click="start(d.term, d.kinds)">Start</button></div>
        </template>
        <template v-else-if="d.kind === 'paste'">
          <h3>Paste an answer for {{ d.ai.display_name }}</h3>
          <div class="s muted">1. Ask the AI on its own page with this prompt (<a @click="copy">copy</a>):</div>
          <pre>{{ d.prompt }}</pre>
          <div class="s muted">2. Paste its whole answer:</div>
          <textarea class="form-control" v-model="d.text" aria-label="Answer"></textarea>
          <div v-if="d.error" class="text-danger s mt-2">{{ d.error }}</div>
          <div v-if="d.busy" class="muted s mt-2">Saving, and making the summary again. This takes about 20 seconds.</div>
          <div class="btns"><button class="btn btn-light" @click="close" :disabled="d.busy">Cancel</button><button class="btn btn-primary" @click="save" :disabled="d.busy">Save and redo the summary</button></div>
        </template>
      </div>
    </div>`,
};

/* ---------- the app ---------- */

const PAGES = { home: Home, progress: Progress, internet: Internet, compare: Compare, ai: Ai, answer: AnswerPage, history: History };

createApp({
  components: { Dialogs },
  setup() {
    const page = computed(() => PAGES[route.name] || Home);
    const key = computed(() => route.name + '/' + (route.id || ''));
    return { page, key };
  },
  template: `<component :is="page" :key="key"/><Dialogs/>`,
}).mount('#app');
