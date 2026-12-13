'use strict';
// Text/runs only: no pasted HTML, remote resources, browser storage or model calls.
class NotesEditor {
  constructor(options) {
    this.options = options;
    this.el = id => document.getElementById(id);
    this.root = this.el('notes-content');
    this.job = null; this.dirty = false; this.saving = null; this.timer = null;
    this.history = []; this.position = -1; this.sequence = 0; this.busy = false;
    this.el('notes-undo').onclick = () => this.undo(-1);
    this.el('notes-redo').onclick = () => this.undo(1);
    this.el('notes-save').onclick = () => this.flush().catch(e => this.error(e));
    this.el('notes-original').onclick = () => { this.showOriginal = !this.showOriginal; this.render(); };
    this.el('notes-restore').onclick = () => this.switchVersion(false);
    this.el('notes-recover').onclick = () => this.switchVersion(true);
    this.el('notes-jump').onchange = e => this.jumpToSection(e.target.value);
    this.el('notes-section').onclick = async () => {
      if (!this.removeSection()) return;
      try { await this.flush(); } catch (error) { this.error(error); }
    };
    this.el('notes-reload').onclick = async () => {
      if (this.unsaved && !confirm('Discard unsaved editor changes and reload the last locally saved version?')) return;
      const job = this.job;
      this.reloadPending = true; this.setBusy(true);
      try {
        if (this.saving) await this.saving.catch(() => {});
        clearTimeout(this.timer);
        const data = await this.options.api(`/api/jobs/${job}/notes-document`);
        if (this.job !== job) return;
        this.dirty = false; this.load(job, data, false, true);
      } catch (e) { if (this.job === job) this.error(e); }
      finally { if (this.job === job) { this.reloadPending = false; this.setBusy(false); } }
    };
    this.el('notes-preview-button').onclick = async () => {
      const job = this.job;
      this.previewPreparing = true;
      this.setBusy(true);
      try {
        await this.flush();
        if (this.job !== job) return;
        await this.options.api(`/api/jobs/${job}/notes-preview`, {sha256: this.document.sha256});
        if (this.job !== job) return;
        this.previewPreparing = false; this.waitingPreview = true; this.setBusy(true); this.status('Building PDF from the saved document…');
      } catch (e) { if (this.job === job) { this.previewPreparing = false; this.setBusy(false); this.error(e); } }
    };
    this.el('notes-close-preview').onclick = () => this.hidePreview();
    for (const [id, action] of [['notes-bold', () => this.mark('bold')], ['notes-italic', () => this.mark('italic')],
      ['notes-add', () => this.insert()], ['notes-remove', () => this.remove()],
      ['notes-up', () => this.move(-1)], ['notes-down', () => this.move(1)]]) {
      this.el(id).onmousedown = e => e.preventDefault();
      this.el(id).onclick = action;
    }
    this.el('notes-format').onchange = () => {
      const block = this.selectedBlock(); if (!block) return;
      const value = this.el('notes-format').value;
      block.kind = value[0] === 'h' ? 'heading' : value;
      block.level = block.kind === 'heading' ? Number(value[1]) : 0;
      this.commit(); this.render(this.selected, this.caret);
    };
    this.root.addEventListener('focusin', e => {
      const editor = e.target.closest('[data-editor]'); if (!editor) return;
      this.selected = editor.dataset.editor; this.updateToolbar();
    });
    document.addEventListener('selectionchange', () => this.rememberSelection());
    this.root.addEventListener('input', e => {
      const editor = e.target.closest('[data-editor]');
      if (!editor || this.busy || this.showOriginal) return;
      const block = this.blocks.find(b => b.id === editor.dataset.editor);
      block.runs = this.readRuns(editor); this.rememberSelection(); this.commit(); this.decorate();
      if (block.kind === 'heading') this.updateSections();
    });
    this.root.addEventListener('beforeinput', e => {
      if (e.inputType === 'historyUndo' || e.inputType === 'historyRedo') {
        e.preventDefault(); this.undo(e.inputType === 'historyUndo' ? -1 : 1);
      } else if (['formatBold', 'formatItalic'].includes(e.inputType)) {
        e.preventDefault(); this.mark(e.inputType === 'formatBold' ? 'bold' : 'italic');
      } else if (['insertParagraph', 'insertLineBreak'].includes(e.inputType)) {
        e.preventDefault(); this.split();
      }
    });
    this.root.addEventListener('keydown', e => {
      if ((e.ctrlKey || e.metaKey) && !e.altKey) {
        const key = e.key.toLowerCase();
        if (['z', 'y', 'b', 'i', 's'].includes(key)) e.preventDefault();
        if (key === 'z' || key === 'y') this.undo(key === 'y' || e.shiftKey ? 1 : -1);
        if (key === 'b' || key === 'i') this.mark(key === 'b' ? 'bold' : 'italic');
        if (key === 's') this.flush().catch(error => this.error(error));
      } else if (e.key === 'Backspace' && this.caret?.start === 0 && this.caret?.end === 0) {
        e.preventDefault(); this.mergePrevious();
      }
    });
    this.root.addEventListener('paste', e => {
      e.preventDefault(); this.paste(e.clipboardData.getData('text/plain'));
    });
    this.root.addEventListener('drop', e => e.preventDefault());
  }
  async switchVersion(recover) {
    const job = this.job;
    if (!job || this.busy || !confirm(recover
      ? 'Replace the draft with the edits saved before Restore AI Notes? You can undo this in this tab.'
      : 'Save your edits and restore AI notes? Reload Saved will show the restored version. Recover previous edits keeps one backup until the next restore or job cleanup.')) return;
    this.switching = true; this.setBusy(true);
    try {
      await this.flush();
      if (job !== this.job) return;
      const previous = this.document;
      const saved = await this.options.api('/api/jobs/' + job + (recover ? '/notes-recover' : '/notes-restore'), {sha256: previous.sha256});
      if (job !== this.job) return;
      this.canRecover ||= previous.user_modified;
      this.document = saved; this.showOriginal = false;
      this.blocks = this.editable(saved.blocks); this.selected = this.blocks[0]?.id;
      this.hidePreview(); this.snapshot(); this.render();
      this.status((recover ? 'Previous edits recovered' : 'AI notes restored') + ' - saved revision ' + saved.revision);
    } catch (error) { if (job === this.job) this.error(error); }
    finally { if (job === this.job) { this.switching = false; this.setBusy(false); } }
  }
  get unsaved() { return this.dirty || Boolean(this.saving); }
  editable(blocks) { return blocks.map(b => ({id: b.id, kind: b.kind, level: b.level, runs: structuredClone(b.runs), origins: [...b.origins]})); }
  node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
  status(text) { this.el('notes-save-state').textContent = text; }
  error(e) { this.status('Not saved or exported. Your editor changes remain in this tab.'); this.options.error(e); }
  clear() {
    clearTimeout(this.timer); this.job = null; this.switching = false; this.blocks = []; this.dirty = false;
    this.previewPreparing = false; this.reloadPending = false;
    this.history = []; this.position = -1; this.hidePreview();
    this.el('notes-more').open = false; this.el('notes-controls').hidden = true; this.root.replaceChildren();
  }
  load(job, envelope, busy, force = false) {
    if (this.job === job && (this.switching || this.unsaved || (!force && envelope.document.revision < this.document.revision && envelope.document.ai_sha256 === this.document.ai_sha256) || (!force && this.document.sha256 === envelope.document.sha256))) { this.setBusy(busy); return; }
    this.canRecover = envelope.can_recover; this.hidePreview();
    this.job = job; this.document = envelope.document; this.original = envelope.original;
    this.blocks = this.editable(this.document.blocks); this.showOriginal = false;
    this.baseline = new Map(this.original.blocks.map(b => [b.id, b]));
    this.history = []; this.position = -1; this.selected = this.blocks[0]?.id;
    this.dirty = false; this.snapshot(); this.busy = busy;
    this.el('notes-controls').hidden = false; this.render();
    this.status(`Saved locally · Document revision ${this.document.revision}`);
  }
  setBusy(value) {
    this.busy = value || Boolean(this.previewPreparing || this.reloadPending || this.switching);
    this.root.querySelectorAll('[data-editor]').forEach(el => { el.contentEditable = String(!this.busy && !this.showOriginal); });
    this.updateToolbar();
  }
  updateToolbar() {
    const disabled = !this.job || this.busy || this.showOriginal;
    this.el('notes-toolbar').querySelectorAll('button,select').forEach(el => { el.disabled = disabled; });
    this.el('notes-jump').disabled = this.busy || !this.hasSections;
    this.el('notes-undo').disabled = disabled || this.position <= 0;
    this.el('notes-redo').disabled = disabled || this.position >= this.history.length - 1;
    this.el('notes-save').disabled = !this.job || this.busy || this.showOriginal;
    this.el('notes-preview-button').disabled = !this.job || this.busy;
    this.el('notes-restore').disabled = !this.job || this.busy;
    this.el('notes-recover').hidden = !this.canRecover;
    this.el('notes-recover').disabled = this.busy;
    this.el('notes-section').disabled = disabled || this.selectedBlock()?.kind !== 'heading';
    this.el('notes-reload').disabled = !this.job || this.busy;
    this.el('notes-original').textContent = this.showOriginal ? 'Return to Editable Draft' : 'View AI Original';
    const block = this.selectedBlock();
    if (block) this.el('notes-format').value = block.kind === 'heading' ? 'h' + block.level : block.kind;
  }
  selectedBlock() { return this.blocks?.find(b => b.id === this.selected); }
  rememberSelection() {
    const selection = window.getSelection(); if (!selection?.rangeCount) return;
    const range = selection.getRangeAt(0);
    const element = range.startContainer.nodeType === 1 ? range.startContainer : range.startContainer.parentElement;
    const editor = element?.closest('[data-editor]');
    if (!editor || !this.root.contains(editor) || !editor.contains(range.endContainer)) return;
    const prefix = range.cloneRange(); prefix.selectNodeContents(editor); prefix.setEnd(range.startContainer, range.startOffset);
    this.selected = editor.dataset.editor;
    this.caret = {start: prefix.toString().length, end: prefix.toString().length + range.toString().length};
    this.updateToolbar();
  }
  readRuns(element, bold = false, italic = false, runs = []) {
    for (const child of element.childNodes) {
      if (child.nodeType === 3) runs.push({text: child.textContent, bold, italic});
      else if (child.nodeType === 1) {
        const tag = child.tagName;
        if (tag === 'BR') runs.push({text: '\n', bold, italic});
        else this.readRuns(child, bold || ['B', 'STRONG'].includes(tag), italic || ['I', 'EM'].includes(tag), runs);
      }
    }
    return this.normalize(runs);
  }
  normalize(runs) {
    const output = [];
    for (const run of runs) {
      if (!run.text) continue;
      const previous = output[output.length - 1];
      if (previous && previous.bold === run.bold && previous.italic === run.italic) previous.text += run.text;
      else output.push({...run});
    }
    return output;
  }
  slice(runs, start, end = Infinity) {
    let at = 0; const result = [];
    for (const run of runs) {
      const a = Math.max(0, start - at), b = Math.min(run.text.length, end - at);
      if (b > a) result.push({...run, text: run.text.slice(a, b)});
      at += run.text.length;
    }
    return result;
  }
  focus(id, caret = {start: 0, end: 0}) {
    const editor = [...this.root.querySelectorAll('[data-editor]')].find(el => el.dataset.editor === id);
    if (!editor || this.busy || this.showOriginal) return;
    editor.focus(); this.selected = id;
    if (!editor.firstChild) editor.append(document.createTextNode(''));
    const locate = offset => {
      const walker = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT); let text, last;
      while ((text = walker.nextNode())) { last = text; if (offset <= text.length) return [text, offset]; offset -= text.length; }
      return [last || editor, last?.length || 0];
    };
    const range = document.createRange(), start = locate(caret.start), end = locate(caret.end);
    range.setStart(...start); range.setEnd(...end);
    const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range);
    this.caret = caret;
  }
  render(focusId, caret) {
    this.root.replaceChildren();
    const blocks = this.showOriginal ? this.original.blocks : this.blocks;
    this.root.classList.toggle('original-view', this.showOriginal);
    let number = 0;
    for (const block of blocks) {
      const row = this.node('div', undefined, 'document-block'); row.dataset.block = block.id;
      number = block.kind === 'number' ? number + 1 : 0;
      row.append(this.node('span', number ? `${number}.` : block.kind === 'bullet' ? '•' : '', 'block-bullet'));
      const editor = this.node(block.kind === 'heading' ? 'h' + (block.level + 1) : 'div', undefined, 'block-editor');
      editor.dataset.editor = block.id; editor.contentEditable = String(!this.busy && !this.showOriginal);
      editor.setAttribute('role', 'textbox'); editor.setAttribute('aria-multiline', 'true');
      editor.setAttribute('aria-label', `${block.kind} ${blocks.indexOf(block) + 1}`);
      editor.spellcheck = false; // Browser/cloud spell-check configuration is outside app control.
      for (const run of block.runs) {
        let text = document.createTextNode(run.text);
        if (run.italic) { const em = this.node('em'); em.append(text); text = em; }
        if (run.bold) { const strong = this.node('strong'); strong.append(text); text = strong; }
        editor.append(text);
      }
      const refs = this.node('div', undefined, 'block-references');
      row.append(editor, refs); this.root.append(row);
    }
    if (!blocks.length) this.root.append(this.node('p', 'This document is empty. Add a paragraph to begin.', 'empty'));
    this.updateSections(); this.decorate(); this.updateToolbar();
    if (focusId) this.focus(focusId, caret);
  }
  decorate() {
    const blocks = this.showOriginal ? this.original.blocks : this.blocks;
    const indexed = new Map(blocks.map(b => [b.id, b]));
    const represented = new Set(blocks.flatMap(b => b.origins));
    const removed = this.original.blocks.filter(b => !represented.has(b.id)).length;
    this.el('notes-coverage').textContent = this.showOriginal ? 'AI original · read only. Your editable draft is preserved.' :
      `Editable draft · wording changes clear passage references. ${removed ? `${removed} original blocks removed; review information coverage.` : 'Review manual changes against the source.'}`;
    if (this.original.fallback_used || this.original.warnings?.length) {
      this.el('notes-coverage').textContent += ` Reconstruction warning: ${this.original.fallback_used ? 'extractive fallback is present. ' : ''}${this.original.warnings?.length || 0} processing warnings. Review the source and thematic relationships.`;
    }
    for (const row of this.root.querySelectorAll('[data-block]')) {
      const block = indexed.get(row.dataset.block), original = this.baseline.get(block.id);
      const unchanged = original && JSON.stringify(this.editable([block])) === JSON.stringify(this.editable([original]));
      const refs = row.querySelector('.block-references'); refs.replaceChildren();
      refs.append(this.node('span', !unchanged ? 'User-modified · not automatically verified' : block.kind === 'heading' ? 'AI heading · review organization' : original.verification === 'ai-reconstructed-unverified' ? 'AI reconstructed · semantic review required' : 'Extractive source wording', unchanged ? 'provenance' : 'provenance modified'));
      const seen = new Set();
      const sameWording = original && JSON.stringify(block.origins) === JSON.stringify([block.id]) && block.runs.map(r => r.text).join('') === original.runs.map(r => r.text).join('');
      let citationTarget = refs;
      if (sameWording && new Set(original.sources.map(r => r.source_id)).size > 8) {
        const details = this.node('details');
        details.append(this.node('summary', `${new Set(original.sources.map(r => r.source_id)).size} source passages`));
        refs.append(details); citationTarget = details;
      }
      for (const ref of sameWording ? original.sources : []) {
        if (seen.has(ref.source_id)) continue; seen.add(ref.source_id);
        const link = this.node('button', `${ref.source_id} · ${this.options.stamp(ref.start)}`, 'citation'); link.type = 'button';
        link.onclick = () => this.options.source(ref.source_id); citationTarget.append(link);
      }
      if (!seen.size) refs.append(this.node('span', 'No passage reference', 'provenance'));
    }
  }
  snapshot() {
    this.history = this.history.slice(0, this.position + 1);
    const value = JSON.stringify({blocks: this.blocks, selected: this.selected, caret: this.caret});
    this.history.push(value);
    let bytes = this.history.reduce((n, item) => n + item.length * 2, 0);
    while (this.history.length > 2 && (this.history.length > 100 || bytes > 16 * 1024 * 1024)) bytes -= this.history.shift().length * 2;
    this.position = this.history.length - 1;
  }
  changed() {
    this.sequence++; this.dirty = true; this.hidePreview(); this.status('Unsaved changes · autosaving locally…');
    clearTimeout(this.timer); this.timer = setTimeout(() => this.flush().catch(e => this.error(e)), 700);
    this.updateToolbar();
  }
  commit() { this.snapshot(); this.changed(); }
  undo(direction) {
    if (this.busy || this.showOriginal || this.position + direction < 0 || this.position + direction >= this.history.length) return;
    this.position += direction; const state = JSON.parse(this.history[this.position]);
    this.blocks = state.blocks; this.selected = state.selected; this.caret = state.caret;
    this.changed(); this.render(this.selected, this.caret);
  }
  mark(name) {
    const block = this.selectedBlock(), range = this.caret;
    if (!block || !range || range.start === range.end || this.busy || this.showOriginal) { this.status('Select text in a passage to apply bold or italics.'); return; }
    const selected = this.slice(block.runs, range.start, range.end), enabled = !selected.every(run => run[name]);
    block.runs = this.normalize([...this.slice(block.runs, 0, range.start), ...selected.map(run => ({...run, [name]: enabled})), ...this.slice(block.runs, range.end)]);
    this.commit(); this.render(block.id, range);
  }
  fresh(runs = [], origins = []) { return {id: 'u' + crypto.randomUUID().replaceAll('-', ''), kind: 'paragraph', level: 0, runs, origins: [...origins]}; }
  insert() {
    if (this.busy || this.showOriginal) return;
    const index = this.blocks.findIndex(b => b.id === this.selected), block = this.fresh();
    this.blocks.splice(index + 1, 0, block); this.selected = block.id; this.caret = {start: 0, end: 0};
    this.commit(); this.render(block.id, this.caret);
  }
  updateSections() {
    const menu = this.el('notes-jump');
    const blocks = this.showOriginal ? this.original.blocks : this.blocks;
    const headings = blocks.filter(b => b.kind === 'heading');
    menu.replaceChildren(this.node('option', headings.length ? 'Choose a heading' : 'No headings'));
    menu.firstChild.value = '';
    for (const [i, heading] of headings.entries()) {
      const title = heading.runs.map(r => r.text).join('').trim() || 'Untitled';
      const option = this.node('option', (i + 1) + '. ' + title);
      option.value = heading.id;
      menu.append(option);
    }
    this.hasSections = headings.length > 0;
    menu.disabled = this.busy || !this.hasSections;
  }
  jumpToSection(id) {
    if (!id || this.busy) return;
    const heading = [...this.root.querySelectorAll('[data-editor]')].find(el => el.dataset.editor === id);
    if (!heading) return;
    if (!this.showOriginal) this.focus(id);
    heading.scrollIntoView({block: 'center'});
    this.el('notes-jump').value = '';
  }
  removeSection(ask = confirm) {
    const heading = this.selectedBlock();
    if (this.busy || this.showOriginal || heading?.kind !== 'heading') return;
    const start = this.blocks.indexOf(heading);
    let end = start + 1;
    while (end < this.blocks.length) {
      const next = this.blocks[end];
      if (next.kind === 'heading' && next.level <= heading.level) break;
      end++;
    }
    if (!ask('Remove this heading and its entire section, including subsections? You can undo this.')) return;
    this.blocks.splice(start, end - start);
    this.selected = this.blocks[Math.min(start, this.blocks.length - 1)]?.id;
    this.commit(); this.render(this.selected);
    return true;
  }
  remove() {
    if (this.busy || this.showOriginal) return;
    const index = this.blocks.findIndex(b => b.id === this.selected); if (index < 0) return;
    this.blocks.splice(index, 1); this.selected = this.blocks[Math.min(index, this.blocks.length - 1)]?.id;
    this.commit(); this.render(this.selected);
  }
  move(direction) {
    if (this.busy || this.showOriginal) return;
    const index = this.blocks.findIndex(b => b.id === this.selected), target = index + direction;
    if (index < 0 || target < 0 || target >= this.blocks.length) return;
    [this.blocks[index], this.blocks[target]] = [this.blocks[target], this.blocks[index]];
    this.commit(); this.render(this.selected, this.caret);
  }
  split() { this.paste('\n'); }
  paste(text) {
    const block = this.selectedBlock(); if (!block || this.busy || this.showOriginal) return;
    const range = this.caret || {start: 0, end: 0}, lines = text.replaceAll('\r\n', '\n').replaceAll('\r', '\n').split('\n');
    const before = this.slice(block.runs, 0, range.start), after = this.slice(block.runs, range.end);
    const run = text => ({text, bold: false, italic: false});
    const index = this.blocks.indexOf(block);
    block.runs = this.normalize([...before, run(lines[0]), ...(lines.length === 1 ? after : [])]);
    const added = lines.slice(1).map((line, i) => this.fresh(this.normalize([run(line), ...(i === lines.length - 2 ? after : [])])));
    this.blocks.splice(index + 1, 0, ...added);
    const last = added[added.length - 1] || block;
    this.selected = last.id; const offset = lines.length === 1 ? range.start + text.length : lines[lines.length - 1].length;
    this.caret = {start: offset, end: offset}; this.commit(); this.render(last.id, this.caret);
  }
  mergePrevious() {
    if (this.busy || this.showOriginal) return;
    const index = this.blocks.findIndex(b => b.id === this.selected); if (index < 1) return;
    const block = this.blocks[index], previous = this.blocks[index - 1], offset = previous.runs.reduce((n, r) => n + r.text.length, 0);
    previous.runs = this.normalize([...previous.runs, ...block.runs]);
    previous.origins = [...new Set([...previous.origins, ...block.origins])];
    this.blocks.splice(index, 1); this.selected = previous.id; this.caret = {start: offset, end: offset};
    this.commit(); this.render(previous.id, this.caret);
  }
  async flush() {
    clearTimeout(this.timer);
    if (this.saving) { await this.saving; if (this.dirty) return this.flush(); return; }
    if (!this.dirty || !this.job) return;
    this.saving = (async () => {
      while (this.dirty) {
        const sequence = this.sequence, job = this.job, blocks = structuredClone(this.blocks);
        this.status('Saving locally…');
        const result = await this.options.api(`/api/jobs/${job}/notes-document`, {sha256: this.document.sha256, blocks});
        if (this.job !== job) return;
        this.options.saved?.();
        this.document = result; this.dirty = sequence !== this.sequence;
      }
      this.status(`Saved locally · Document revision ${this.document.revision}`);
    })();
    try { await this.saving; } finally { this.saving = null; }
  }
  hidePreview() {
    this.el('notes-preview-open').removeAttribute('href'); this.el('notes-preview-panel').hidden = true; this.el('notes-preview-frame').removeAttribute('src');
    this.waitingPreview = false;
  }
  updatePreview(job) {
    if (!this.waitingPreview || this.job !== job.id) return;
    if (job.status === 'error' || job.status === 'cancelled') { this.waitingPreview = false; this.status('PDF was not generated. Your saved notes remain available.'); return; }
    if (job.exports.includes('notes.pdf') && !this.busy && !this.unsaved) {
      const url = `/api/jobs/${job.id}/notes-preview?v=${this.document.sha256}`;
      this.el('notes-preview-frame').src = url; this.el('notes-preview-open').href = url;
      this.el('notes-preview-panel').hidden = false; this.waitingPreview = false;
      this.status(`PDF preview ready · Document revision ${this.document.revision}`);
    }
  }
}
