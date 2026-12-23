// Run with the existing V8 evaluator. DOM doubles: not a real-browser test.
async function runDownloadUITests(appSource) {
  const checks = [];
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  function fixture() {
    const elements = new Map(), requests = [], downloads = [], timers = [], revoked = [];
    class Element {
      constructor(tag) { this.tagName = tag; this.children = []; this.dataset = {}; this.hidden = false; this.classList = {toggle() {}}; }
      append(...children) { for (const child of children) { this.children.push(child); child.parent = this; } }
      replaceChildren(...children) { this.children.forEach(c => { c.parent = null; }); this.children = []; this.append(...children); }
      remove() { if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this); this.parent = null; }
      setAttribute(key, value) { this[key] = value; }
      removeAttribute(key) { delete this[key]; }
      pause() {}
      load() {}
      click() { if (this.tagName === 'a') downloads.push({url: this.href, filename: this.download}); else return this.onclick?.({preventDefault() {}}); }
    }
    const document = {getElementById(id) { if (!elements.has(id)) elements.set(id, new Element('div')); return elements.get(id); },
      createElement: tag => new Element(tag), querySelectorAll: () => [], body: new Element('body')};
    class Editor { constructor(options) { this.options = options; this.document = {sha256: 'document-hash'}; } async flush() {} clear() {} hidePreview() {} setBusy() {} updatePreview() {} }
    const window = {confirm: () => true, addEventListener() {}};
    document.getElementById('storage-dialog').showModal = function () {
      this.returnValue = window.confirm(document.getElementById('storage-effect').textContent) ? 'confirmed' : 'cancel';
      this.onclose();
    };
    let response = async path => ({ok: true, status: 200, json: async () => path === '/api/config' ? {token: 'synthetic', models: [], runtime_approved: true} : [], blob: async () => ({key: path})});
    const fetch = async (path, options) => { requests.push({path, options}); return response(path, options); };
    let sequence = 0;
    const URL = {createObjectURL: () => 'blob:synthetic-' + ++sequence, revokeObjectURL: url => revoked.push(url)};
    const app = new Function('document', 'NotesEditor', 'fetch', 'window', 'URL', 'setInterval', 'setTimeout', appSource +
      '\nreturn {renderDownloads,refreshCurrent,notesEditor,api,setCurrent(job){current=job;source={sha256:"source-hash"};navigation++;}};')(
        document, Editor, fetch, window, URL, () => 1, fn => timers.push(fn));
    const job = {id: 'a'.repeat(32), history: false, notes: true,
      exports: ['transcript.json', 'notes-edited.json', 'notes.json', 'transcript.pdf', 'notes.pdf']};
    app.setCurrent(job);
    return {app, job, document, requests, downloads, timers, revoked, window,
      respond(fn) { response = fn; }, links: () => document.getElementById('downloads').children.flatMap(c => c.download ? [c] : c.children.filter(b => b.download))};
  }
  async function ready() { const f = fixture(); for (let i = 0; i < 10; i++) await Promise.resolve(); f.requests.length = 0; f.app.renderDownloads(f.job); return f; }
  const click = link => link.onclick({preventDefault() {}});
  for (const allow of [false, true]) {
    const f = await ready();
    f.respond(async path => ({ok: true, json: async () => path.endsWith('media-preview')
      ? {bytes: 1048576, count: 2, token: 'preview'} : {...f.job, status: 'complete', notes: false}}));
    let prompt = '';
    f.window.confirm = text => { prompt = text; return allow; };
    await f.document.getElementById('release-media').onclick();
    const releases = f.requests.filter(r => r.path.endsWith('release-media'));
    assert(prompt.includes('1.0 MiB') && prompt.includes('Playback'), 'Missing space or playback warning');
    assert(releases.length === Number(allow), 'Unexpected release after preview');
    if (allow) assert(JSON.parse(releases[0].options.body).token === 'preview', 'Missing preview token');
    checks.push('media cleanup ' + (allow ? 'confirmed' : 'cancelled'));
  }
  {
    const f = await ready(), links = f.links();
    f.app.renderDownloads({...f.job});
    assert(f.links().every((link, i) => link === links[i]), 'Polling replaced live download links and keyboard/pointer targets');
    checks.push('unchanged polling preserves live links and focus targets');
  }
  {
    const f = await ready(), links = f.links();
    for (const index of [4, 0, 1, 2, 3, 4, 3, 2, 1, 0, 4, 4]) await click(links[index]);
    assert(f.downloads.length === 12, 'A repeated or reordered download was lost');
    assert(new Set(f.downloads.map(d => d.url)).size === 12, 'Downloads shared a stale/revoked object URL');
    assert(f.requests.every(r => !r.options?.method || r.options.method === 'GET'), 'Download performed a mutation/cleanup');
    assert(f.revoked.length === 0, 'Object URL revoked before browser handoff');
    f.timers.forEach(fn => fn());
    assert(f.revoked.length === 12, 'Temporary object URLs leaked');
    await click(links[4]);
    assert(f.downloads.length === 13 && !f.revoked.includes(f.downloads[12].url), 'Repeat reused an expired object URL');
    checks.push('all five formats download repeatedly in mixed order without cleanup, including after object URL expiry');
  }
  {
    const f = await ready();
    f.respond(async () => ({ok: false, status: 404, json: async () => ({error: 'EXPORT_NOT_READY'})}));
    await click(f.links()[4]);
    assert(f.downloads.length === 0 && f.document.getElementById('notice').className === 'error', 'HTTP failure was silent or downloaded as a file');
    assert(f.links().length === 4, 'Unavailable export link remained active');
    checks.push('failed/missing export is visible and its stale link is removed');
  }
  {
    const f = await ready();
    f.respond(async () => { throw new TypeError('synthetic disconnected server'); });
    await click(f.links()[0]);
    assert(f.downloads.length === 0 && f.document.getElementById('notice').className === 'error', 'Network failure was silent');
    assert(f.links().length === 5, 'Transient network failure erased retry links');
    checks.push('network failure is visible and retry remains available');
  }
  for (const path of ['download', 'poll']) {
    const f = await ready();
    f.respond(async () => ({ok: false, status: 404, json: async () => ({error: 'JOB_NOT_FOUND'})}));
    if (path === 'download') await click(f.links()[4]); else await f.app.refreshCurrent();
    assert(f.links().length === 0 && f.document.getElementById('notice').className === 'error', 'Removed job left silent active exports: ' + path);
    checks.push('job removed in another tab retires links and reports failure during ' + path);
  }
  for (const history of [false, true]) {
    const f = await ready(); f.job.history = history;
    f.respond(async (path, options) => ({ok: true, status: 200, json: async () => options?.method === 'POST' ? {removed: !history} : path === '/api/jobs' ? [] : f.job}));
    await f.document.getElementById('cleanup').onclick();
    assert(f.requests.filter(r => r.options?.method === 'POST').length === 1, 'Confirmation did not exclusively control cleanup');
    assert(f.links().length === (history ? 5 : 0), 'Wrong links after export confirmation');
    checks.push('explicit confirmation ' + (history ? 'retains history and download links' : 'retires purged temporary exports'));
  }
  {
    const f = await ready(); f.window.confirm = () => false;
    f.respond(async () => ({ok: true, status: 200, json: async () => f.job}));
    await f.document.getElementById('cleanup').onclick();
    assert(f.links().length === 5 && !f.requests.some(r => r.options?.method === 'POST'), 'Cancelled confirmation mutated data');
    checks.push('cancelled confirmation preserves every export');
  }
  {
    const f = await ready();
    let builds = 0, reads = 0;
    f.respond(async (path, options) => {
      if (path.endsWith('/notes-preview')) {
        assert(JSON.parse(options.body).sha256 === 'document-hash', 'unbound regeneration');
        builds++;
        return {ok: true, json: async () => ({ok: true})};
      }
      if (path.endsWith(f.job.id)) return {ok: true, json: async () => ({status: 'complete'})};
      assert(path.endsWith('/notes.pdf?v=document-hash'), 'unbound PDF request');
      if (++reads === 1) return {ok: false, status: 404, json: async () => ({error: 'EXPORT_NOT_READY'})};
      return {ok: true, blob: async () => ({})};
    });
    const direct = click(f.links()[0]);
    for (let i = 0; i < 30 && !f.timers.length; i++) await Promise.resolve();
    assert(f.timers.length === 1, 'PDF wait not scheduled');
    f.timers.shift()();
    await direct;
    await click(f.links()[0]);
    assert(builds === 1 && reads === 3 && f.downloads.length === 2, 'direct PDF regeneration/cache');
    checks.push('direct PDF builds once and repeats without opening preview');
  }
  {
    const f = await ready(), editor = f.app.notesEditor;
    const notice = f.document.getElementById('notice');
    f.respond(async () => ({ok: false, json: async () => ({error: 'UNKNOWN_ACTION'})}));
    await f.app.api('/api/jobs/' + f.job.id + '/notes-restore', {}).catch(editor.options.error);
    assert(!notice.hidden && notice.textContent.includes('notes-restore'), 'failed action not identified');
    editor.options.saved();
    assert(notice.hidden, 'old editor error persisted after successful save');
    checks.push('server action error identifies the rejected route and clears on save');
  }
  for (const history of [false, true]) {
    const f = await ready();
    f.job.history = history;
    f.respond(async () => ({ok: true, json: async () => []}));
    await f.document.getElementById('delete').onclick();
    assert(f.requests[0].path === '/api/jobs/' + f.job.id + '/delete', 'delete used wrong action');
    assert(f.requests[1].path === '/api/jobs' && !f.links().length, 'list or exports stale after delete');
    checks.push('explicit delete refreshes list with history ' + history);
  }
  return checks;
}
