'use strict';
const $ = id => document.getElementById(id);
let token = '', current = null, source = null, notes = null, dirty = false, page = 0, shownHash = '', lastNotes = '', pending = false;
let navigation = 0;
let downloadListKey = '', savedRevisionLabel;
const pageSize = 20;
const busyStates = new Set(['queued', 'transcribing', 'organizing', 'exporting']);
const messages = {
  KEEP_MEDIA_FOR_RECOVERY: 'Media kept for recovery. Finish processing and check all saved documents before cleanup.',
  MEDIA_PREVIEW_CHANGED: 'The files changed. Preview media cleanup again.',
  MEDIA_CHANGED: 'The working copy changed. Cleanup stopped.',
  INVALID_SAVED_PDF: 'A saved PDF is incomplete or changed. Regenerate the PDFs before media cleanup.',
  UNSAFE_MEDIA: 'LocalAtSN could not verify the working media. Cleanup stopped.',
  NO_SPEECH_DETECTED_REVIEW_AUDIO_OR_USE_REFERENCE_PROFILE: 'No speech was detected. Check the recording and language. The original recognition profile is available in local configuration if quiet speech was missed.',
  LOCALATSN_RUNTIME_REUSE_APPROVAL_REQUIRED: 'The existing ASR/PDF runtime needs a LocalAtSN approval record. See docs/RUNTIME_REUSE.md.',
  MODEL_NOT_INSTALLED_LOCALLY: 'The selected model is not installed locally. Select an existing model; the app never downloads one.',
  LOCAL_MODEL_INITIALIZATION_FAILED: 'The local model could not initialize after bounded loading attempts. Your transcript is retained. Review the local runtime diagnostics before retrying; this is not an output-length failure.',
  THEMATIC_RECONSTRUCTION_FAILED_TRANSCRIPT_RETAINED: 'The model could not produce a complete theme map. Your transcript is saved. Select another installed model in a new job or retry.',
  VALIDATE_CORRECTIONS_BEFORE_CONTINUING: 'Validate the transcript before continuing with structured notes.',
  ANOTHER_JOB_IS_RUNNING: 'Another job is running. Finish or cancel it first.',
  PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON: 'The PDF font does not support a character in this document. Your JSON export remains available.',
  JOB_NOT_FOUND: 'This job is no longer available. Its temporary files may have been removed after export confirmation. Files already saved to your computer are unaffected.',
  EXPORT_NOT_READY: 'This export is no longer available. Review the current files or regenerate the PDFs from your saved documents.',
  REVISION_CONFLICT_RELOAD: 'This transcript changed in another tab. Reload the job before saving.',
  DOCUMENT_REVISION_CONFLICT_RELOAD: 'This document changed in another tab. Your unsaved changes remain here. Copy any text you need, then use Reload saved version to reconcile.',
  HISTORY_CHANGED_REVIEW_EXPORT_CONFIRMATION: 'The history setting changed in another tab. Review the current setting before confirming export again.',
  NOTES_EDITS_PRESENT_RESTORE_OR_EXPORT_FIRST: 'An edited notes draft is saved. Export it before changing the transcript or regenerating AI notes. To replace it, restore the AI original in the notes editor first. PDF regeneration keeps your edits.',
  INSUFFICIENT_DISK_SPACE: 'There is not enough free disk space for the upload and temporary audio.',
  DURATION_EXCEEDS_FIVE_HOURS_OR_INVALID: 'The recording exceeds five hours or has invalid timestamps.'
};
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function notify(text, error = false) { delete $('notice').dataset.editor; $('notice').textContent = text; $('notice').className = error ? 'error' : ''; $('notice').hidden = !text; }
function readable(error) { const code = error.message || String(error); if (error.action) return 'The server did not recognize ' + error.action + '. Copy any unsaved text before restarting LocalAtSN and reloading this tab.'; return messages[code] || `The operation stopped (${code}). Saved transcripts remain available. See the troubleshooting guide.`; }
async function api(path, body) {
  const options = body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json', 'X-LocalAtSN-Token': token}, body: JSON.stringify(body)};
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) {
    if (result.error === 'UNKNOWN_ACTION') {
      throw Object.assign(new Error(result.error), {action: path.split('/').pop()});
    }
    throw new Error(result.error || 'REQUEST_FAILED');
  }
  return result;
}
function stamp(seconds) { const n = Math.floor(seconds); return [Math.floor(n / 3600), Math.floor(n / 60) % 60, n % 60].map(v => String(v).padStart(2, '0')).join(':'); }
const notesEditor = new NotesEditor({api, stamp, error: error => {
  notify(readable(error), true); $('notice').dataset.editor = 'true';
}, saved: () => { if ($('notice').dataset.editor) notify(''); }, source: id => { $('search').value = ''; tab('transcript'); renderSegments(id); }});
async function confirmLeave() {
  try { await notesEditor.flush(); } catch (error) { notify(readable(error), true); return false; }
  return !dirty || window.confirm('You have unsaved transcript corrections. Discard these corrections?');
}
function tab(name) {
  for (const id of ['transcript', 'notes', 'exports']) { $(`${id}-tab`).setAttribute('aria-selected', String(id === name)); $(`${id}-panel`).hidden = id !== name; }
}
for (const name of ['transcript', 'notes', 'exports']) $(`${name}-tab`).onclick = () => tab(name);
$('new-job').onclick = async () => {
  if (!await confirmLeave()) return;
  leaveWorkspace();
  await loadJobs();
};
function leaveWorkspace() {
  navigation++;
  notesEditor.clear();
  current = source = notes = null; dirty = false; shownHash = lastNotes = ''; clearDownloads(); $('workspace').hidden = true; $('welcome').hidden = false; notify('');
}
let jobsRequest = 0;
async function loadJobs() {
  const request = ++jobsRequest;
  const jobs = await api('/api/jobs');
  if (request !== jobsRequest) return;
  $('jobs').replaceChildren();
  if (!jobs.length) $('jobs').append(node('p', 'Your current and retained jobs will appear here.', 'empty'));
  for (const job of jobs) {
    const button = node('button', job.name, 'job-button' + (current?.id === job.id ? ' selected' : ''));
    const shortStatus = job.status === 'complete' ? (job.reconstruction_status === 'failed' ? 'Reconstruction failed' : job.reconstruction_status === 'partial' ? 'Partial reconstruction' : job.content_mode === 'extractive' ? 'Extractive document' : 'Ready for review') : job.status;
    button.append(node('small', `${shortStatus} · ${job.history ? 'History on' : 'Working files'}`));
    button.onclick = () => selectJob(job.id).catch(e => notify(readable(e), true));
    $('jobs').append(button);
  }
}
async function selectJob(id) {
  if (!await confirmLeave()) return;
  const selection = ++navigation;
  const selected = await api(`/api/jobs/${id}`);
  if (selection !== navigation) return;
  current = selected; source = notes = null; dirty = false; page = 0; shownHash = lastNotes = '';
  notesEditor.clear();
  $('search').value = ''; $('welcome').hidden = true; $('workspace').hidden = false;
  $('segments').replaceChildren(); $('notes-content').replaceChildren();
  const player = $('player'); player.pause(); player.removeAttribute('src');
  tab('transcript'); notify(''); await refreshCurrent(); await loadJobs();
}
async function refreshCurrent() {
  if (!current) return;
  const id = current.id;
  const selection = navigation;
  let job;
  try { job = await api(`/api/jobs/${id}`); }
  catch (error) {
    if (error.message !== 'JOB_NOT_FOUND') throw error;
    if (current?.id === id && selection === navigation) {
      clearDownloads(messages.JOB_NOT_FOUND); notesEditor.hidePreview(); $('cleanup').disabled = true;
      notify(messages.JOB_NOT_FOUND, true);
    }
    return;
  }
  if (!current || current.id !== id || selection !== navigation) return;
  current = job;
  const busy = busyStates.has(job.status);
  $('job-title').textContent = job.name;
  $('job-status').textContent = job.status === 'complete' ? (job.reconstruction_status === 'failed' ? 'Exported · reconstruction failed' : job.reconstruction_status === 'partial' ? 'Exported · partial reconstruction' : job.content_mode === 'extractive' ? 'Exported · extractive document' : job.fallback_used ? 'Exported · fallback needs review' : job.note_warnings ? 'Exported · warnings need review' : 'Ready for review') : job.status.replaceAll('_', ' ');
  $('stage').textContent = job.stage;
  $('timing').textContent = job.total_seconds ? `Last run: ${job.total_seconds.toFixed(1)} seconds` : '';
  if (busy && !job.progress) $('progress').removeAttribute('value'); else $('progress').value = job.progress || 0;
  $('job-help').textContent = job.error ? readable(new Error(job.error)) : job.status === 'review' ? 'Review the source text, then validate your corrections and continue.' : 'The raw transcript is preserved. Notes and exports always identify their source version.';
  $('job-help').classList.toggle('warning', Boolean(job.note_warnings || job.fallback_used || job.export_errors?.length));
  if (job.asr_warning_count) $('job-help').textContent += ` ASR review warning: ${job.asr_warning_count} original segments fall in digitally silent intervals. Review the marked passages against the recording.`;
  if (job.note_warnings || job.fallback_used) $('job-help').textContent += ` Reconstruction needs review. ${job.fallback_used ? 'Extractive fallback is present. ' : ''}${job.note_warnings || 0} processing warnings: ${(job.note_warning_codes || []).join(', ')}.`;
  if (job.export_errors?.length) $('job-help').textContent += ` Partial export failure: ${job.export_errors.join(', ')}. Available files can still be saved; retry PDFs without rerunning recognition.`;
  const mediaBlocked = job.status !== 'complete' || ['failed', 'partial'].includes(job.reconstruction_status);
  $('cleanup').disabled = busy || !job.transcript || dirty || notesEditor.unsaved || Boolean(job.media_file && mediaBlocked);
  $('release-media').hidden = !job.media_file;
  $('release-media').disabled = mediaBlocked || dirty || notesEditor.unsaved;
  if (job.media_cleanup_pending && job.media_file) $('job-help').textContent += ' Working media retained. Review media cleanup under Exports & storage.';
  $('cleanup').textContent = job.history ? 'Confirm exports and keep job' : 'Confirm exports and remove job';
  $('cancel').hidden = !busy;
  $('retry').hidden = busy || job.mode === 'transcription';
  $('retry').textContent = !job.transcript ? 'Retry transcription' : job.notes ? 'Regenerate notes' : 'Generate notes';
  // A transcription-only error can also restart ASR.
  if (!busy && !job.transcript && job.media_file) { $('retry').hidden = false; $('retry').textContent = 'Retry transcription'; }
  $('retry-pdfs').hidden = busy || !job.transcript;
  $('save').hidden = !job.transcript;
  $('save').disabled = busy;
  $('keep-history').checked = job.history;
  if (job.transcript && !dirty && shownHash !== job.source_sha256) {
    const fetched = await api(`/api/jobs/${id}/transcript.json`);
    if (!current || current.id !== id || selection !== navigation || dirty) return;
    source = fetched;
    shownHash = source.sha256; renderSegments();
  }
  $('revision').textContent = source ? `Revision ${source.revision} · ${source.reviewed ? 'Human validated' : 'Unreviewed'} · ${source.segments.length} timestamped segments` : 'The transcript will appear here after transcription.';
  if ($('player').dataset.media !== (job.media_file || '')) {
    $('player').dataset.media = job.media_file || '';
    $('player').removeAttribute('src');
    document.querySelectorAll('.segment button').forEach(button => { button.disabled = !job.media_file; });
  }
  if (job.media_file && !$('player').getAttribute('src')) $('player').src = `/api/jobs/${id}/media`;
  $('player').hidden = !job.media_file; $('playback-help').hidden = !job.media_file;
  if (job.notes && lastNotes !== job.updated && !notesEditor.unsaved) {
    const fetched = await api(`/api/jobs/${id}/notes-document`);
    if (!current || current.id !== id || selection !== navigation) return;
    notesEditor.load(id, fetched, busy); lastNotes = job.updated;
  }
  if (!job.notes && !notesEditor.unsaved) { notes = null; notesEditor.clear(); $('notes-content').replaceChildren(node('p', 'Structured notes will appear after the transcript is processed.', 'empty')); }
  if (!job.notes && notesEditor.unsaved) notify('The saved source or notes changed in another tab. Your unsaved editor text remains here; copy it before reloading or reconciling versions.', true);
  notesEditor.setBusy(busy); notesEditor.updatePreview(job);
  renderDownloads(job);
  document.querySelectorAll('.segment textarea').forEach(el => { el.disabled = busy; });
}
function renderSegments(focusId) {
  const container = $('segments'); container.replaceChildren();
  if (!source) return;
  const query = $('search').value.trim().toLocaleLowerCase();
  const filtered = source.segments.filter(s => !query || s.text.toLocaleLowerCase().includes(query) || s.id.includes(query));
  if (focusId) { const index = filtered.findIndex(s => s.id === focusId); if (index >= 0) page = Math.floor(index / pageSize); }
  const count = Math.max(1, Math.ceil(filtered.length / pageSize)); page = Math.min(page, count - 1);
  for (const segment of filtered.slice(page * pageSize, (page + 1) * pageSize)) {
    const row = node('div', undefined, 'segment'); row.id = segment.id;
    const play = node('button', stamp(segment.start)); play.type = 'button'; play.append(node('small', segment.id));
    if (current.asr_silence_ids?.includes(segment.id)) play.append(node('small', 'Review silence'));
    play.setAttribute('aria-label', `Play ${segment.id} at ${stamp(segment.start)}`); play.disabled = !current.media_file;
    play.onclick = () => { const player = $('player'); player.currentTime = segment.start; player.dataset.end = String(segment.end); player.play().catch(() => notify('Playback is unavailable for this format in your browser. The timestamped transcript remains accessible.')); };
    const editor = node('textarea'); editor.value = segment.text; editor.setAttribute('aria-label', `Transcript ${segment.id}`); editor.disabled = busyStates.has(current.status);
    editor.oninput = () => { segment.text = editor.value; dirty = true; $('revision').textContent = `Revision ${source.revision} · Unsaved corrections`; };
    row.append(play, editor); container.append(row);
  }
  if (!filtered.length) container.append(node('p', 'No matching passages.', 'empty'));
  $('page').textContent = `Page ${page + 1} of ${count} · ${filtered.length} passages`;
  $('previous').disabled = page === 0; $('next').disabled = page + 1 >= count;
  if (focusId) { const target = document.getElementById(focusId); target?.classList.add('search-hit'); target?.scrollIntoView({behavior: 'smooth', block: 'center'}); }
}
$('player').ontimeupdate = () => { const player = $('player'); if (player.dataset.end && player.currentTime >= Number(player.dataset.end)) { player.pause(); delete player.dataset.end; } };
$('player').onerror = () => notify('This browser cannot play the uploaded media. Transcription and timestamp references remain available.');
$('search').oninput = () => { page = 0; renderSegments(); };
$('previous').onclick = () => { page--; renderSegments(); };
$('next').onclick = () => { page++; renderSegments(); };
function clearDownloads(message = 'Exports will appear as processing completes.') {
  downloadListKey = '';
  $('downloads').replaceChildren(node('p', message, 'empty'));
}
async function savedNotesResponse(id, key) {
  await notesEditor.flush();
  if (current?.id !== id || notesEditor.switching) throw new Error('WAIT_FOR_JOB_BEFORE_EDITING');
  const hash = notesEditor.document.sha256, base = '/api/jobs/' + id;
  const get = () => fetch(base + '/' + key + '?v=' + hash, {cache: 'no-store'});
  let response = await get();
  if (response.ok || key !== 'notes.pdf' || ![400, 404].includes(response.status)) return {response, hash};
  const failure = await response.json().catch(() => ({}));
  if (!failure.error?.startsWith('EXPORT_')) throw new Error(failure.error || 'PDF_DOWNLOAD_FAILED');
  notify('Preparing your saved notes PDF...');
  await api(base + '/notes-preview', {sha256: hash});
  for (;;) {
    await new Promise(resolve => setTimeout(resolve, 500));
    if (current?.id !== id) throw new Error('JOB_SELECTION_CHANGED');
    const job = await api(base);
    if (busyStates.has(job.status)) continue;
    if (job.error || job.status === 'cancelled') throw new Error(job.error || 'PDF_CANCELLED');
    if (notesEditor.unsaved || hash !== notesEditor.document.sha256) throw new Error('DOCUMENT_REVISION_CONFLICT_RELOAD');
    return {response: await get(), hash};
  }
}
async function downloadFile(link, id, key) {
  try {
    const isDraft = key === 'notes.pdf' || key === 'notes-edited.json';
    const {response, hash} = isDraft ? await savedNotesResponse(id, key)
      : {response: await fetch(link.href, {cache: 'no-store'})};
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      const code = result.error || `HTTP_${response.status}`;
      if (code.startsWith('EXPORT_')) { link.remove(); downloadListKey = ''; }
      throw new Error(code);
    }
    const blob = await response.blob();
    if (current?.id !== id) return;
    if (isDraft && (notesEditor.unsaved || hash !== notesEditor.document.sha256)) throw new Error('DOCUMENT_REVISION_CONFLICT_RELOAD');
    const url = URL.createObjectURL(blob);
    const save = node('a'); save.href = url; save.download = link.download;
    document.body.append(save);
    try { save.click(); }
    finally { save.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000); }
    // A browser handoff is not proof that the owner saved the file. Cleanup
    // remains a separate explicit confirmation, never a download callback.
    notify('Download requested. Check your browser\'s Downloads panel before confirming that all exports are saved.');
  } catch (error) {
    if (error.message === 'JOB_NOT_FOUND' && current?.id === id) {
      clearDownloads(messages.JOB_NOT_FOUND); notesEditor.hidePreview(); $('cleanup').disabled = true;
    }
    notify('Download failed. ' + readable(error), true);
  }
}
function renderDownloads(job) {
  const grid = $('downloads');
  const transcript = job.exports.filter(k => k.startsWith('transcript'));
  const key = JSON.stringify([job.id, transcript, job.notes, source?.revision]);
  const revision = 'Document revision ' + (notesEditor.document?.revision ?? 0);
  if (key === downloadListKey) {
    if (savedRevisionLabel) savedRevisionLabel.textContent = revision;
    return;
  }
  savedRevisionLabel = null;
  downloadListKey = key;
  grid.replaceChildren();
  function add(parent, file, title, label, cls) {
    const control = node('button', label, cls);
    control.type = 'button'; control.href = '/api/jobs/' + job.id + '/' + file;
    control.download = title + '.' + file.split('.').pop();
    control.onclick = async () => {
      if (control.disabled) return;
      control.disabled = true;
      try { await downloadFile(control, job.id, file); }
      finally { control.disabled = false; }
    };
    parent.append(control);
  }
  function card(title, description, revision, pdf, json) {
    const panel = node('section', undefined, 'card');
    const label = node('p', revision, 'help');
    if (pdf === 'notes.pdf') savedRevisionLabel = label;
    panel.append(node('h3', title), node('p', description), label);
    if (pdf) add(panel, pdf, title, 'Download PDF', 'primary');
    if (json) add(panel, json, title, 'Download JSON', 'secondary');
    grid.append(panel);
  }
  if (job.notes) card('Structured Notes', 'Latest saved version, including your edits.',
    revision, 'notes.pdf', 'notes-edited.json');
  if (transcript.length) card('Full Transcript', 'Complete timestamped transcript.',
    'Revision ' + source?.revision + (job.notes ? ' used for reconstruction' : ''),
    transcript.includes('transcript.pdf') && 'transcript.pdf', 'transcript.json');
  if (job.notes) add(grid, 'notes.json', 'Original AI Notes', 'Original AI Notes - JSON', 'subtle');
  if (!job.notes && !transcript.length) grid.append(node('p', 'Exports will appear as processing completes.', 'empty'));
}
async function action(name, data = {}) {
  if (!current || pending) return; pending = true;
  try { await notesEditor.flush(); await api(`/api/jobs/${current.id}/${name}`, data); notify(''); await refreshCurrent(); await loadJobs(); }
  catch (error) { notify(readable(error), true); }
  finally { pending = false; }
}
$('save').onclick = async () => {
  if (!source || pending) return; pending = true; $('save').disabled = true;
  const id = current.id, selection = navigation;
  try {
    await notesEditor.flush();
    const texts = Object.fromEntries(source.segments.map(s => [s.id, s.text]));
    const saved = await api(`/api/jobs/${id}/correct`, {texts, sha256: source.sha256});
    if (!current || current.id !== id || selection !== navigation) return;
    navigation++; source = saved;
    shownHash = source.sha256; dirty = false; lastNotes = ''; await refreshCurrent();
    notify('Transcript validated and saved. Generate notes or regenerate the transcript PDF to use this exact version.');
  } catch (error) { notify(readable(error), true); }
  finally { pending = false; $('save').disabled = !current || busyStates.has(current.status); }
};
$('retry').onclick = () => { if (dirty) notify('Save and validate your corrections before generating notes.', true); else action('retry'); };
$('retry-pdfs').onclick = () => { if (dirty) notify('Save your corrections before exporting.', true); else action('retry', {pdf_only: true}); };
$('cancel').onclick = () => action('cancel');
$('keep-history').onchange = () => action('history', {enabled: $('keep-history').checked});
function confirmStorage(job, effect, action) {
  const dialog = $('storage-dialog');
  $('storage-name').textContent = job.name;
  $('storage-effect').textContent = effect;
  $('storage-accept').textContent = action;
  dialog.returnValue = '';
  return new Promise(resolve => {
    dialog.onclose = () => resolve(dialog.returnValue === 'confirmed');
    dialog.showModal();
  });
}
async function removeJob() {
  if (!current || pending) return;
  const id = current.id, selection = navigation;
  pending = true;
  try {
    if (!await confirmStorage(current, 'Delete this job and all its working files regardless of history? This cannot be undone.', 'Delete job')) return;
    await notesEditor.flush();
    if (current?.id !== id || selection !== navigation) return;
    if (current.media_file) stopPlayback();
    await api('/api/jobs/' + id + '/delete', {});
    if (current?.id === id && selection === navigation) {
      leaveWorkspace();
    }
    await loadJobs();
  } catch (error) { notify(readable(error), true); }
  finally { pending = false; }
}
function mediaSize(plan) {
  const size = plan.bytes >= 1073741824 ? (plan.bytes / 1073741824).toFixed(2) + ' GiB' :
    (plan.bytes / 1048576).toFixed(1) + ' MiB';
  return size + ' of working media (' + plan.count + (plan.count === 1 ? ' file)' : ' files)');
}
function mediaSummary(plan) {
  return 'Release ' + mediaSize(plan) + '? Playback will stop. Saved documents stay in this job. Check that you have the original recording. Originals and downloads stay on disk.';
}
function stopPlayback() {
  $('player').pause(); $('player').removeAttribute('src'); $('player').load();
}
$('release-media').onclick = async () => {
  if (!current || pending || dirty || notesEditor.unsaved) return;
  const id = current.id, selection = navigation;
  pending = true;
  try {
    const plan = await api('/api/jobs/' + id + '/media-preview', {});
    if (selection !== navigation || dirty || notesEditor.unsaved) return;
    if (!await confirmStorage(current, mediaSummary(plan), 'Remove media')) return;
    if (selection !== navigation || dirty || notesEditor.unsaved) return;
    stopPlayback();
    await api('/api/jobs/' + id + '/release-media', {token: plan.token, confirmed: true});
    notify('Working media removed. Saved documents retained.');
    await refreshCurrent();
  } catch (error) { notify(readable(error), true); }
  finally { pending = false; }
};
$('cleanup').onclick = async () => {
  if (!current || pending || dirty) return;
  pending = true;
  const id = current.id, selection = navigation;
  try {
    await notesEditor.flush();
    const job = await api('/api/jobs/' + id);
    if (current?.id !== id || selection !== navigation || dirty || notesEditor.unsaved) return;
    // Confirm only the version displayed/saved in this tab, never silently
    // substitute a newer draft from another tab just before deleting work.
    const documentHash = job.notes ? notesEditor.document?.sha256 : null;
    const plan = job.media_file && (!job.history || job.owned_upload) ? await api('/api/jobs/' + id + '/media-preview', {}) : null;
    if (selection !== navigation || dirty || notesEditor.unsaved) return;
    const effect = job.history ? (plan ? mediaSummary(plan) : 'This job stays in history.') :
      'History is OFF. Remove this job and all its documents' + (plan ? ', including ' + mediaSize(plan) : '') + '? Originals and downloaded exports stay on disk.';
    const accept = job.history ? (plan ? 'Keep job and remove media' : 'Keep job') : 'Remove job';
    if (!await confirmStorage(job, 'Confirm you saved your exports. ' + effect, accept)) return;
    if (selection !== navigation || dirty || notesEditor.unsaved) return;
    if (plan) stopPlayback();
    const result = await api(`/api/jobs/${id}/confirm-export`, {exports_saved: true, source_sha256: source.sha256, document_sha256: documentHash, history: job.history, media_token: plan?.token});
    if (plan && !result.removed && selection === navigation) await refreshCurrent();
    if (result.removed && current?.id === id && navigation === selection) leaveWorkspace();
    notify(result.removed ? 'Export confirmed. Temporary working data was removed; original files and downloaded exports remain.' : 'Export confirmed. This job is retained in local history.');
    await loadJobs();
  } catch (error) { notify(readable(error), true); }
  finally { pending = false; }
};
$('delete').onclick = removeJob;
$('file').onchange = () => { $('file-label').textContent = $('file').files[0]?.name || 'Choose an audio or video file'; };
$('upload-form').onsubmit = async event => {
  event.preventDefault(); const file = $('file').files[0]; if (!file || pending) return;
  pending = true; $('start').disabled = true; notify('Uploading to this computer. Keep this page open until the upload finishes.');
  try {
    const mode = document.querySelector('input[name=mode]:checked').value;
    const query = new URLSearchParams({name: file.name, mode, model: $('model').value, language: $('language').value, history: String($('history').checked)});
    const response = await fetch(`/api/jobs?${query}`, {method: 'POST', headers: {'Content-Type': 'application/octet-stream', 'X-LocalAtSN-Token': token}, body: file});
    const result = await response.json(); if (!response.ok) throw new Error(result.error);
    await selectJob(result.id); notify('');
  } catch (error) { notify(readable(error), true); await loadJobs(); }
  finally { pending = false; $('start').disabled = false; }
};
$('stop-server').onclick = async () => { if (!await confirmLeave()) return; try { await api('/api/shutdown', {}); notify('LocalAtSN has stopped. Saved working files remain available at the next launch.'); clearInterval(poll); } catch (e) { notify(readable(e), true); } };
window.addEventListener('beforeunload', event => { if (dirty || notesEditor.unsaved) { event.preventDefault(); event.returnValue = ''; } });
let polling = false;
const poll = setInterval(async () => { if (polling || pending) return; polling = true; try { if (current) await refreshCurrent(); await loadJobs(); } catch { notify('The local server is unavailable. Restart LocalAtSN to recover saved jobs.', true); } finally { polling = false; } }, 2500);
(async () => {
  try {
    const config = await api('/api/config'); token = config.token;
    $('model').replaceChildren();
    for (const model of config.models) { const option = node('option', model); option.value = model; option.selected = model === config.default_model; $('model').append(option); }
    if (!config.models.length) { const option = node('option', 'No local models available'); option.value = ''; $('model').append(option); }
    $('runtime-status').textContent = config.runtime_approved ? 'Existing local ASR/PDF runtime configured' : 'ASR/PDF runtime approval required';
    await loadJobs();
  } catch (e) { notify(readable(e), true); }
})();
