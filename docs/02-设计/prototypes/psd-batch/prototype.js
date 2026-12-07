'use strict';

const byId = id => document.getElementById(id);
const panel = byId('batch-panel');
const createView = byId('batch-create');
const progressView = byId('batch-status');
const picker = byId('directory-picker');
const batchPicker = byId('batch-list');
const filter = byId('state-filter');
const rows = byId('file-progress');
const batches = [];
const pageSize = 8;
const outputFolder = '工具制作';
const outputLocation = '工具制作（与源文件夹同级）';
const stages = ['读取 PSD', '提取裁片', '写入 PSD', '验证输出'];
const states = {waiting: '等待上传', uploading: '上传中', queued: '排队中',
  processing: '处理中', success: '已保存', 'save-pending': '裁片完成，待保存', failed: '失败'};
const sample = [
  ['01-春季外套/XS.psd', 54000000], ['01-春季外套/S.psd', 61200000],
  ['01-春季外套/M.psd', 92400000], ['02-夏季衬衫/M.PSD', 75800000, 'timeout'],
  ['02-夏季衬衫/L.psd', 29400000], ['02-夏季衬衫/XL.psd', 43200000, 'invalid'],
  ['03-秋季长裤/2XL.psd', 116100000], ['03-秋季长裤/3XL.psd', 189800000],
  ['03-秋季长裤/4XL.psd', 242600000]
];

let selection;
let selectedBatch;
let page = 0;
let timer;
let renderKey = '';

function bytesText(bytes) {
  return bytes >= 1e9 ? (bytes / 1e9).toFixed(2) + ' GB' : (bytes / 1e6).toFixed(1) + ' MB';
}

function selectDirectory(name, files, ignored, isExample = false) {
  selection = {name, files, isExample};
  byId('directory-name').textContent = name;
  const total = files.reduce((sum, file) => sum + file.bytes, 0);
  byId('directory-info').textContent = files.length
    ? files.length + ' 个 PSD · ' + bytesText(total) + (ignored ? ' · 忽略 ' + ignored + ' 个其他文件' : '')
    : '文件夹中没有可处理的 PSD，请重新选择。';
  if (name === outputFolder) {
    byId('directory-info').textContent = '请选择原件所在的文件夹。工具制作目录用于存放结果。';
  }
  byId('begin-batch').disabled = files.length === 0 || name === outputFolder;
  byId('output-location').textContent = isExample ? '服装样板/' + outputFolder : outputLocation;
}

byId('choose-directory').onclick = () => picker.click();
picker.onchange = () => {
  const entries = Array.from(picker.files);
  const root = entries[0]?.webkitRelativePath.split('/')[0] || '所选文件夹';
  const files = [];
  for (const file of entries) {
    const relativeParts = file.webkitRelativePath.split('/').slice(1);
    if (!/\.psd$/i.test(file.name) || relativeParts.slice(0, -1).includes(outputFolder)) continue;
    files.push({path: relativeParts.join('/') || file.name, bytes: file.size});
  }
  selectDirectory(root, files, entries.length - files.length);
  picker.value = '';
};
byId('load-example').onclick = () => selectDirectory('原始PSD', sample.map(([path, bytes, outcome], index) =>
  ({path, bytes, outcome, savePending: index === 1})), 0, true);

function endOfQueue(now, finish) {
  return batches.reduce((end, batch) =>
    batch.files.reduce((last, file) => Math.max(last, finish(file)), end), now);
}

byId('begin-batch').onclick = () => {
  if (!selection || byId('begin-batch').disabled) return;
  const now = Date.now();
  const uploadMs = 1800;
  const processMs = 6400;
  const exampleHistory = 4;
  // Only demo batches share a known parent folder in this offline prototype.
  const copyNumber = selection.isExample ? batches.filter(batch => batch.isExample).length + 1 : 1;
  let nextUpload = endOfQueue(now, file => file.uploadedAt);
  let nextProcess = endOfQueue(now, file => file.processAt + file.processMs);
  const files = selection.files.map((source, index) => {
    const file = {...source, savePath: copyNumber > 1
      ? source.path.replace(/\.psd$/i, extension => ' (' + copyNumber + ')' + extension)
      : source.path};
    if (selection.isExample && index < exampleHistory) {
      const processAt = now - (exampleHistory - index) * processMs;
      return {...file, index, uploadAt: processAt - uploadMs, uploadedAt: processAt, processAt, processMs};
    }
    const uploadAt = nextUpload;
    nextUpload += uploadMs;
    const processAt = Math.max(nextProcess, nextUpload);
    nextProcess = processAt + processMs;
    return {...file, index, uploadAt, uploadedAt: nextUpload, processAt, processMs};
  });
  const batch = {id: batches.length + 1, name: selection.name, isExample: selection.isExample, files};
  batches.unshift(batch);
  selection = undefined;
  byId('directory-name').textContent = '尚未选择文件夹';
  byId('directory-info').textContent = '包含子文件夹。仅识别 .psd 文件。';
  byId('begin-batch').disabled = true;
  byId('output-location').textContent = outputLocation;
  openProgress(byId('progress-title'));
};

function statusAt(file, now) {
  if (now < file.uploadAt) return {state: 'waiting', detail: '等待前序文件完成上传'};
  if (now < file.uploadedAt) {
    const progress = Math.floor(100 * (now - file.uploadAt) / (file.uploadedAt - file.uploadAt));
    return {state: 'uploading', detail: '已上传 ' + progress + '% · ' + bytesText(file.bytes), percent: progress};
  }
  if (now < file.processAt) return {state: 'queued', detail: '已上传，等待处理'};
  if (now < file.processAt + file.processMs) {
    const stage = Math.floor(stages.length * (now - file.processAt) / file.processMs);
    return {state: 'processing', detail: stages[stage], stage};
  }
  if (file.outcome === 'timeout') return {state: 'failed', detail: '处理超时，可重试', action: '重试'};
  if (file.outcome === 'invalid') return {state: 'failed', detail: '文件无法读取，请检查原件后重新提交'};
  if (file.savePending) return {state: 'save-pending', detail: '模拟写入失败，裁片结果已保留', action: '重试保存'};
  return {state: 'success', detail: outputFolder + '/' + file.savePath};
}

function make(tag, label, className) {
  const node = document.createElement(tag);
  node.textContent = label;
  if (className) node.className = className;
  return node;
}

function renderRow(file, progress) {
  const row = make('li', '', 'batch-row');
  const main = make('div', '', 'batch-row-main');
  main.append(make('strong', file.path));
  if (progress.stage === undefined) main.append(make('p', progress.detail));
  const side = make('div', '', 'batch-row-side');
  const badge = make('span', states[progress.state], 'batch-label');
  badge.dataset.state = progress.state;
  side.append(badge);
  if (progress.action) {
    const button = make('button', progress.action);
    button.type = 'button';
    button.dataset.index = file.index;
    button.setAttribute('aria-label', progress.action + ' ' + file.path);
    side.append(button);
  }
  row.append(main, side);
  if (progress.percent !== undefined) {
    const meter = make('progress', '', 'batch-upload-meter');
    meter.max = 100;
    meter.value = progress.percent;
    meter.setAttribute('aria-label', file.path + ' 上传进度');
    row.append(meter);
  }
  if (progress.stage !== undefined) {
    const steps = make('ol', '', 'batch-stages');
    steps.setAttribute('aria-label', file.path + ' 裁片阶段');
    stages.forEach((stage, index) => {
      const step = make('li', stage);
      if (index < progress.stage) step.dataset.complete = '';
      if (index === progress.stage) step.setAttribute('aria-current', 'step');
      steps.append(step);
    });
    row.append(steps);
  }
  return row;
}

function renderFileRows(items) {
  const keys = new Set(items.map(({file}) => selectedBatch.id + ':' + file.index));
  const existing = new Map();
  for (const row of Array.from(rows.children)) {
    if (keys.has(row.dataset.fileKey)) existing.set(row.dataset.fileKey, row);
    else row.remove();
  }
  if (!items.length) {
    rows.append(make('li', '当前筛选下没有文件。', 'batch-row'));
    return;
  }
  items.forEach(({file, progress}, index) => {
    const fileKey = selectedBatch.id + ':' + file.index;
    const stateKey = JSON.stringify(progress);
    const previous = existing.get(fileKey);
    if (previous?.dataset.stateKey === stateKey) return;
    const row = renderRow(file, progress);
    row.dataset.fileKey = fileKey;
    row.dataset.stateKey = stateKey;
    if (previous) previous.replaceWith(row);
    else rows.insertBefore(row, rows.children[index] || null);
  });
}

function matchesFilter(state) {
  if (filter.value === 'all') return true;
  if (filter.value === 'active') return state !== 'success' && state !== 'save-pending' && state !== 'failed';
  return state === filter.value;
}

function renderProgress() {
  const now = Date.now();
  const files = selectedBatch.files.map(file => ({file, progress: statusAt(file, now)}));
  const success = files.filter(({progress}) => progress.state === 'success').length;
  const failed = files.filter(({progress}) => progress.state === 'failed').length;
  const pending = files.filter(({progress}) => progress.state === 'save-pending').length;
  const ended = success + failed + pending;
  const allDone = ended === files.length;
  const processing = files.find(({progress}) => progress.state === 'processing');
  const uploading = files.find(({progress}) => progress.state === 'uploading');
  let phase = '等待处理';
  if (allDone) phase = failed || pending ? '裁片已结束' : '全部完成';
  else if (processing) phase = '裁片处理中';
  else if (uploading) phase = '正在上传';
  byId('batch-phase').textContent = phase;
  byId('batch-count').textContent = '裁片已结束 ' + ended + ' / ' + files.length;
  byId('saved-count').textContent = success;
  byId('pending-count').textContent = pending;
  byId('failed-count').textContent = failed;
  byId('remaining-count').textContent = files.length - ended;
  const activity = byId('batch-activity');
  const activityText = processing ? processing.file.path + ' · ' + processing.progress.detail
    : uploading ? uploading.file.path + ' · 上传中' : '';
  if (activity.textContent !== activityText) activity.textContent = activityText;
  activity.hidden = !activityText;
  const meter = byId('batch-meter');
  meter.max = files.length;
  meter.value = ended;
  const filtered = files.filter(({progress}) => matchesFilter(progress.state));
  const last = Math.max(0, Math.ceil(filtered.length / pageSize) - 1);
  page = Math.min(page, last);
  byId('batch-pagination').hidden = last === 0;
  byId('page-label').textContent = '第 ' + (page + 1) + ' / ' + (last + 1) + ' 页';
  byId('previous-page').disabled = page === 0;
  byId('next-page').disabled = page === last;
  const items = filtered.slice(page * pageSize, (page + 1) * pageSize);
  const key = JSON.stringify([selectedBatch.id, filter.value,
    items.map(({file, progress}) => [file.index, progress])]);
  if (key !== renderKey) {
    const focus = rows.contains(document.activeElement) ? document.activeElement.dataset.index : null;
    renderFileRows(items);
    if (focus != null && !rows.contains(document.activeElement)) {
      const replacement = rows.querySelector('button[data-index="' + focus + '"]');
      (replacement || filter).focus({preventScroll: true});
    }
    renderKey = key;
  }
  return allDone;
}

function refresh() {
  clearInterval(timer);
  if (!renderProgress()) {
    timer = setInterval(() => {
      if (renderProgress()) clearInterval(timer);
    }, 350);
  }
}

function showNotice(message = '') {
  const notice = byId('batch-notice');
  notice.textContent = message;
  notice.hidden = !message;
}

function openProgress(focus) {
  selectedBatch = batches[0];
  batchPicker.replaceChildren(...batches.map(batch => {
    const option = make('option', batch.name + ' · 批次 ' + batch.id + ' · ' + batch.files.length + ' 个 PSD');
    option.value = batch.id;
    return option;
  }));
  filter.value = 'all';
  page = 0;
  showNotice();
  showBatchProgress(focus);
}

function showBatchProgress(focus = byId('new-batch')) {
  createView.hidden = true;
  progressView.hidden = false;
  panel.setAttribute('aria-labelledby', 'progress-title');
  refresh();
  if (!panel.open) panel.showModal();
  focus.focus();
}

function showBatchCreate() {
  clearInterval(timer);
  progressView.hidden = true;
  createView.hidden = false;
  panel.setAttribute('aria-labelledby', 'batch-title');
  byId('leave-create').textContent = batches.length ? '返回进度' : '关闭 ×';
  if (!panel.open) panel.showModal();
  byId('choose-directory').focus();
}

byId('open-batch').onclick = () => {
  if (batches.length) openProgress();
  else showBatchCreate();
};
byId('new-batch').onclick = showBatchCreate;
byId('leave-create').onclick = () => {
  if (batches.length) showBatchProgress();
  else panel.close();
};
panel.addEventListener('cancel', event => {
  if (!createView.hidden && batches.length) {
    event.preventDefault();
    showBatchProgress();
  }
});
panel.addEventListener('close', () => {
  if (!panel.open) clearInterval(timer);
});
batchPicker.onchange = () => {
  selectedBatch = batches.find(batch => batch.id === Number(batchPicker.value));
  page = 0;
  showNotice();
  refresh();
};
filter.onchange = () => { page = 0; showNotice(); refresh(); };
byId('previous-page').onclick = () => { page -= 1; refresh(); };
byId('next-page').onclick = () => { page += 1; refresh(); };
rows.onclick = event => {
  const button = event.target.closest('button[data-index]');
  if (!button) return;
  const file = selectedBatch.files[Number(button.dataset.index)];
  const now = Date.now();
  const {state} = statusAt(file, now);
  if (state === 'save-pending') {
    file.savePending = false;
    showNotice('已模拟保存到 ' + outputFolder + '/' + file.savePath);
    refresh();
  }
  if (state === 'failed' && file.outcome === 'timeout') {
    const queueEnd = endOfQueue(now, item => item.processAt + item.processMs);
    file.outcome = undefined;
    file.processAt = queueEnd;
    showNotice('已重新排队 · ' + file.path);
    refresh();
  }
};
