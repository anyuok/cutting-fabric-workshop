'use strict';

const { contextBridge, ipcRenderer } = require('electron');

// Desktop identity plus the login call. The page never receives Node APIs.
contextBridge.exposeInMainWorld('garmentDesktop', {
  shell: 'electron',
  localOnly: true,
  savedLogins() {
    return ipcRenderer.invoke('auth:saved');
  },
  forgetLogin(id) {
    return ipcRenderer.invoke('auth:forget', id);
  },
  login(body, options) {
    return ipcRenderer.invoke('auth:login', body, options);
  },
  logout() {
    return ipcRenderer.invoke('auth:logout');
  },
  verify() {
    return ipcRenderer.invoke('auth:verify');
  },
  refresh() {
    return ipcRenderer.invoke('auth:refresh');
  },
  checkForUpdate() {
    return ipcRenderer.invoke('updates:check');
  },
  onTokensUpdated(handler) {
    if (typeof handler !== 'function') return () => {};
    const listener = (_event, payload) => handler(payload);
    ipcRenderer.on('auth:tokens-updated', listener);
    return () => ipcRenderer.removeListener('auth:tokens-updated', listener);
  },
  batch: {
    pickDirectory() {
      return ipcRenderer.invoke('batch:pickDirectory');
    },
    start(payload) {
      return ipcRenderer.invoke('batch:start', payload);
    },
    getStatus() {
      return ipcRenderer.invoke('batch:getStatus');
    },
    dismiss(id) {
      return ipcRenderer.invoke('batch:dismiss', { id });
    },
    stopAll() {
      return ipcRenderer.invoke('batch:stopAll');
    },
    pauseAll() {
      return ipcRenderer.invoke('batch:pauseAll');
    },
    resumeAll() {
      return ipcRenderer.invoke('batch:resumeAll');
    },
    discardUnfinished() {
      return ipcRenderer.invoke('batch:discardUnfinished');
    },
    resolveAfterLogin(identity) {
      return ipcRenderer.invoke('batch:resolveAfterLogin', identity || {});
    },
    onUpdated(handler) {
      if (typeof handler !== 'function') return () => {};
      const listener = (_event, snapshot) => handler(snapshot);
      ipcRenderer.on('batch:updated', listener);
      return () => ipcRenderer.removeListener('batch:updated', listener);
    },
  },
});
