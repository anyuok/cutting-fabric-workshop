'use strict';

/**
 * Electron local batch UI. Isolated from workbench image/pieces/importedPsd.
 * Requires window.garmentDesktop.batch.* (preload). Hidden outside Electron.
 */
(function () {
  const desktop = window.garmentDesktop;
  if (!desktop || desktop.shell !== 'electron' || !desktop.batch) return;

  const byId = (id) => document.getElementById(id);
  const panel = byId('batch-panel');
  const createView = byId('batch-create');
  const progressView = byId('batch-status');
  if (!panel || !createView || !progressView) return;

  const stages = ['reading', 'extracting', 'writing', 'verifying'];
  const stageLabels = {
    reading: '读取 PSD',
    extracting: '提取裁片',
    writing: '写入 PSD',
    verifying: '验证输出',
  };
  const stateLabels = {
    queued: '排队中',
    processing: '处理中',
    saved: '已保存',
    cut_failed: '裁片失败',
    save_failed: '保存失败',
  };

  let selection = null;
  let snapshot = { batches: [], activeBatchId: null };
  let selectedBatchId = null;
  let page = 0;
  const pageSize = 8;

  function bytesText(bytes) {
    return bytes >= 1e9 ? (bytes / 1e9).toFixed(2) + ' GB' : (bytes / 1e6).toFixed(1) + ' MB';
  }

  function openCreate() {
    createView.hidden = false;
    progressView.hidden = true;
    if (!panel.open) panel.showModal();
    else panel.focus();
  }

  function openProgress() {
    createView.hidden = true;
    progressView.hidden = false;
    if (!panel.open) panel.showModal();
    renderProgress();
  }

  function selectDirectoryInfo(info) {
    selection = info;
    byId('batch-directory-name').textContent = info.name || '尚未选择文件夹';
    if (info.error) {
      byId('batch-directory-info').textContent = info.error;
      byId('batch-begin').disabled = true;
      return;
    }
    const files = info.files || [];
    const total = files.reduce((sum, f) => sum + (f.bytes || 0), 0);
    byId('batch-directory-info').textContent = files.length
      ? files.length + ' 个 PSD · ' + bytesText(total) + (info.ignored ? ' · 忽略 ' + info.ignored + ' 个其他项' : '')
      : '文件夹中没有可处理的 PSD，请重新选择。';
    byId('batch-output-location').textContent =
      info.outputRoot ||
      (info.name ? info.name + '工具制作（与源文件夹同级）' : '「文件夹名+工具制作」（与源文件夹同级）');
    byId('batch-begin').disabled = files.length === 0;
  }

  byId('batch-open').onclick = async () => {
    const status = await desktop.batch.getStatus();
    snapshot = status;
    if (status.batches && status.batches.length) {
      selectedBatchId = status.activeBatchId || status.batches[0].id;
      openProgress();
    } else {
      openCreate();
    }
  };

  byId('batch-choose-directory').onclick = async () => {
    const info = await desktop.batch.pickDirectory();
    if (info.canceled) return;
    selectDirectoryInfo(info);
  };

  byId('batch-leave-create').onclick = () => panel.close();
  byId('batch-close-progress').onclick = () => panel.close();

  byId('batch-new').onclick = () => {
    selection = null;
    byId('batch-directory-name').textContent = '尚未选择文件夹';
    byId('batch-directory-info').textContent = '包含子文件夹。仅识别 .psd 文件。';
    byId('batch-output-location').textContent = '「文件夹名+工具制作」（与源文件夹同级）';
    byId('batch-begin').disabled = true;
    openCreate();
  };

  byId('batch-begin').onclick = async () => {
    if (!selection || byId('batch-begin').disabled) return;
    try {
      const started = await desktop.batch.start({
        root: selection.root,
        name: selection.name,
        files: selection.files,
      });
      selectedBatchId = started.id;
      selection = null;
      byId('batch-begin').disabled = true;
      openProgress();
      snapshot = await desktop.batch.getStatus();
      renderProgress();
    } catch (error) {
      byId('batch-directory-info').textContent = error.message || String(error);
    }
  };

  byId('batch-list').onchange = () => {
    selectedBatchId = byId('batch-list').value;
    page = 0;
    renderProgress();
  };

  byId('batch-dismiss').onclick = async () => {
    const batch = currentBatch();
    if (!batch || !batch.ended) return;
    try {
      snapshot = await desktop.batch.dismiss(batch.id);
      const next = (snapshot.batches || [])[0];
      selectedBatchId = next ? next.id : null;
      page = 0;
      if (!next) {
        byId('batch-new').click();
        return;
      }
      renderProgress();
    } catch (error) {
      const notice = byId('batch-notice');
      notice.hidden = false;
      notice.textContent = error.message || String(error);
    }
  };

  byId('batch-state-filter').onchange = () => {
    page = 0;
    renderProgress();
  };

  byId('batch-previous-page').onclick = () => {
    page = Math.max(0, page - 1);
    renderProgress();
  };
  byId('batch-next-page').onclick = () => {
    page += 1;
    renderProgress();
  };

  function currentBatch() {
    const list = snapshot.batches || [];
    return list.find((b) => b.id === selectedBatchId) || list[0];
  }

  function make(tag, text, className) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function renderProgress() {
    const batch = currentBatch();
    const picker = byId('batch-list');
    picker.replaceChildren();
    for (const item of snapshot.batches || []) {
      const opt = document.createElement('option');
      opt.value = item.id;
      opt.textContent = '#' + item.id.slice(0, 6) + ' · ' + item.name + ' · ' + item.total + ' 文件';
      picker.append(opt);
    }
    const dismissBtn = byId('batch-dismiss');
    if (batch) {
      picker.value = batch.id;
      selectedBatchId = batch.id;
      dismissBtn.hidden = !batch.ended;
      const ended = batch.saved + batch.cutFailed + batch.saveFailed;
      byId('batch-phase').textContent = batch.status === 'running'
        ? '处理中'
        : batch.status === 'paused'
          ? '已暂停'
          : batch.status === 'stopped'
            ? '已停止'
            : '已结束';
      byId('batch-count').textContent = ended + ' / ' + batch.total;
      const meter = byId('batch-meter');
      meter.max = Math.max(1, batch.total);
      meter.value = ended;
      byId('batch-saved-count').textContent = String(batch.saved);
      byId('batch-pending-count').textContent = '0';
      byId('batch-failed-count').textContent = String(batch.cutFailed + batch.saveFailed);
      byId('batch-remaining-count').textContent = String(batch.remaining);
      const active = batch.files.find((f) => f.state === 'processing');
      const activity = byId('batch-activity');
      if (active) {
        activity.hidden = false;
        activity.textContent = active.relative + ' · ' + (active.detail || stageLabels[active.stage] || '');
      } else {
        activity.hidden = true;
      }

      const filter = byId('batch-state-filter').value;
      let rows = batch.files.slice();
      if (filter === 'active') rows = rows.filter((f) => f.state === 'queued' || f.state === 'processing');
      else if (filter === 'saved') rows = rows.filter((f) => f.state === 'saved');
      else if (filter === 'failed') rows = rows.filter((f) => f.state === 'cut_failed' || f.state === 'save_failed');

      const pages = Math.max(1, Math.ceil(rows.length / pageSize));
      if (page >= pages) page = pages - 1;
      const slice = rows.slice(page * pageSize, page * pageSize + pageSize);
      const list = byId('batch-file-progress');
      list.replaceChildren();
      for (const file of slice) {
        const row = make('li', null, 'batch-row');
        const main = make('div', null, 'batch-row-main');
        main.append(make('strong', file.relative));
        main.append(make('p', file.detail || stateLabels[file.state] || file.state));
        const side = make('div', null, 'batch-row-side');
        const badge = make('span', stateLabels[file.state] || file.state, 'batch-label');
        badge.dataset.state = file.state;
        side.append(badge);
        row.append(main, side);
        if (file.state === 'processing' || file.stage) {
          const stageList = make('ul', null, 'batch-stages');
          const currentIdx = stages.indexOf(file.stage);
          stages.forEach((stage, index) => {
            const li = make('li', stageLabels[stage]);
            if (file.state === 'saved' || (currentIdx >= 0 && index < currentIdx)) li.dataset.complete = '1';
            if (file.state === 'processing' && index === currentIdx) li.setAttribute('aria-current', 'step');
            stageList.append(li);
          });
          row.append(stageList);
        }
        list.append(row);
      }
      const nav = byId('batch-pagination');
      nav.hidden = rows.length <= pageSize;
      byId('batch-page-label').textContent = '第 ' + (page + 1) + ' / ' + pages + ' 页';
      byId('batch-previous-page').disabled = page <= 0;
      byId('batch-next-page').disabled = page >= pages - 1;
      byId('batch-notice').hidden = true;
    } else {
      dismissBtn.hidden = true;
      byId('batch-phase').textContent = '暂无批次';
      byId('batch-count').textContent = '0 / 0';
      byId('batch-file-progress').replaceChildren();
    }
  }

  if (typeof desktop.batch.onUpdated === 'function') {
    desktop.batch.onUpdated((next) => {
      snapshot = next || snapshot;
      if (!progressView.hidden) renderProgress();
    });
  }

  // Keep panel usable with Escape without aborting the batch.
  panel.addEventListener('cancel', (event) => {
    event.preventDefault();
    panel.close();
  });
})();
