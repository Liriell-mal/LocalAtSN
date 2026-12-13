// Run with the local V8 evaluator. These are state/formatting tests, not browser DOM tests.
async function runEditorModelTests(Editor) {
  const checks = [];
  function assert(value, name) { if (!value) throw new Error(name); }
  const block = (id, text) => ({id, kind: 'paragraph', level: 0, origins: [id], runs: [{text, bold: false, italic: false}]});
  const text = b => b.runs.map(r => r.text).join('');
  function create(blocks = [block('a1', 'Budget 74, not 75.')]) {
    const e = Object.create(Editor.prototype);
    Object.assign(e, {blocks, selected: blocks[0].id, caret: {start: 0, end: 0}, history: [], position: -1,
      sequence: 0, busy: false, showOriginal: false, job: 'job1', dirty: false, saving: null, document: {sha256: 'v0'}});
    e.render = e.hidePreview = e.updateToolbar = e.status = () => {};
    e.snapshot(); return e;
  }
  {
    const e = create(); e.caret = {start: 7, end: 9}; e.mark('bold');
    assert(text(e.blocks[0]) === 'Budget 74, not 75.', 'format changed words');
    assert(e.blocks[0].runs.find(r => r.text === '74').bold, 'selection not bold');
    e.mark('italic'); assert(e.blocks[0].runs.find(r => r.text === '74').italic, 'combined emphasis');
    e.undo(-1); assert(!e.blocks[0].runs.find(r => r.text === '74').italic, 'undo emphasis');
    e.undo(1); assert(e.blocks[0].runs.find(r => r.text === '74').italic, 'redo emphasis');
    e.mark('bold'); assert(!e.blocks[0].runs.find(r => r.text === '74').bold, 'toggle emphasis');
    checks.push('bold/italic selection preserves words; undo/redo and toggle');
  }
  {
    const e = create(); e.caret = {start: 7, end: 7}; e.split();
    assert(e.blocks.length === 2 && text(e.blocks[0]) + text(e.blocks[1]) === 'Budget 74, not 75.', 'split text');
    assert(e.blocks[1].origins.length === 0, 'split inherited unsupported references');
    e.mergePrevious(); assert(e.blocks.length === 1 && text(e.blocks[0]) === 'Budget 74, not 75.', 'merge text');
    assert(e.blocks[0].origins.length === 1, 'merge duplicates reference');
    checks.push('paragraph splitting/merging preserves text; new fragments do not inherit references');
  }
  {
    const e = create(); e.caret = {start: 0, end: 6}; e.paste('<img src="https://invalid/">\nPlain text');
    assert(text(e.blocks[0]) === '<img src="https://invalid/">', 'paste must remain literal text');
    assert(text(e.blocks[1]).startsWith('Plain text '), 'multiline paste');
    assert(e.blocks[1].origins.length === 0, 'pasted paragraph inherited references');
    e.insert(); assert(e.blocks[2].origins.length === 0, 'new paragraph claimed reference');
    e.remove(); assert(e.blocks.length === 2, 'delete block');
    e.undo(-1); assert(e.blocks.length === 3, 'undo delete');
    checks.push('plain-text multiline paste; new block has no invented reference; undo deletion');
  }
  {
    const e = create([block('a1', 'One'), block('a2', 'Two')]); e.move(1);
    assert(e.blocks[0].id === 'a2' && e.blocks[1].origins[0] === 'a1', 'move identity');
    e.undo(-1); assert(e.blocks[0].id === 'a1', 'undo move');
    e.undo(1); assert(e.blocks[0].id === 'a2', 'redo move');
    checks.push('reordering and undo preserve stable provenance');
  }
  {
    const e = create(); const sent = []; let release;
    e.options = {api: async (path, payload) => {
      sent.push(payload);
      if (sent.length === 1) await new Promise(resolve => { release = resolve; });
      return {sha256: 'v' + sent.length, revision: sent.length};
    }};
    e.dirty = true; const saving = e.flush(); await Promise.resolve();
    e.blocks[0].runs[0].text = 'Changed while first save is in flight'; e.sequence++;
    release(); await saving;
    assert(sent.length === 2 && sent[0].sha256 === 'v0' && sent[1].sha256 === 'v1', 'serial save revisions');
    assert(text(sent[0].blocks[0]) === 'Budget 74, not 75.', 'in-flight snapshot mutated');
    assert(text(sent[1].blocks[0]) === 'Changed while first save is in flight' && !e.unsaved, 'latest changes lost');
    checks.push('autosave serializes in-flight changes without losing the latest edit');
  }
  {
    const e = create(); e.options = {api: async () => { throw new Error('DOCUMENT_REVISION_CONFLICT_RELOAD'); }};
    e.dirty = true; let conflict = false;
    try { await e.flush(); } catch { conflict = true; }
    assert(conflict && e.dirty && e.document.sha256 === 'v0' && e.saving === null, 'failed save loses local edit');
    e.setBusy = () => {}; e.load('job1', {document: {sha256: 'other'}}, false);
    assert(text(e.blocks[0]) === 'Budget 74, not 75.', 'poll replaced unsaved draft');
    checks.push('save conflict retains unsaved edits; polling cannot replace them');
  }
  {
    const e = create();
    e.root = {querySelectorAll: () => []}; e.previewPreparing = true;
    e.setBusy(false); assert(e.busy, 'poll unlocked editor during preview preparation');
    e.previewPreparing = false; e.setBusy(false); assert(!e.busy, 'preview lock not released');
    checks.push('polling cannot unlock editing during preview preparation');
  }
  {
    const e = create();
    const dom = {childNodes: [{nodeType: 3, textContent: 'Plain '}, {nodeType: 1, tagName: 'STRONG', childNodes: [
      {nodeType: 3, textContent: 'bold '}, {nodeType: 1, tagName: 'EM', childNodes: [{nodeType: 3, textContent: 'both'}]}]}]};
    const runs = e.readRuns(dom);
    assert(runs.length === 3 && !runs[0].bold && runs[1].bold && runs[2].bold && runs[2].italic, 'inline serialization');
    checks.push('inline text-run serialization preserves nested emphasis');
  }
  {
    const heading = (id, level) => ({...block(id, id), kind: 'heading', level});
    const e = create([heading('a', 2), block('b', 'Body'), heading('c', 3), block('d', 'Sub'), heading('e', 2)]);
    e.removeSection(() => true);
    assert(e.blocks.length === 1 && e.blocks[0].id === 'e', 'section boundary');
    e.undo(-1);
    assert(e.blocks.length === 5 && e.blocks[3].id === 'd', 'undo section removal');
    checks.push('nested section removal stops at peer and is undoable');
  }
  {
    const heading = id => ({...block(id, 'Duplicate'), kind: 'heading', level: 2});
    const e = create([heading('a'), block('b', 'Body'), heading('c'), block('d', 'Keep')]);
    const menu = {replaceChildren(o) { this.firstChild = o; this.items = []; }, append(o) { this.items.push(o); }};
    e.el = () => menu;
    e.node = (tag, text) => ({text});
    let scrolled, sent;
    e.root = {querySelectorAll: () => ['a', 'c'].map(editor => ({dataset: {editor}, scrollIntoView() { scrolled = editor; }}))};
    e.focus = id => { e.selected = id; };
    e.updateSections();
    e.jumpToSection(menu.items[0].value);
    assert(scrolled === 'a' && e.blocks.length === 4 && !e.dirty, 'jump modified draft');
    e.options = {api: async (path, payload) => { sent = {path, payload}; return {sha256: 'v1', revision: 1}; }};
    e.removeSection(() => true);
    await e.flush();
    assert(sent.path === '/api/jobs/job1/notes-document' && sent.payload.blocks.map(b => b.id).join() === 'c,d', 'wrong save action');
    e.updateSections();
    assert(menu.items.length === 1 && menu.items[0].value === 'c', 'stale heading');
    e.original = {blocks: [heading('a'), heading('c')]}; e.showOriginal = true;
    e.updateSections(); e.jumpToSection('a');
    assert(menu.items.length === 2 && e.selected === 'c', 'original changed draft selection');
    checks.push('jump by heading id, remove separately and persist via the document route');
  }
  return {passed: true, checks, count: checks.length, scope: 'V8 state and formatting logic; browser selection/events/layout not exercised'};
}
