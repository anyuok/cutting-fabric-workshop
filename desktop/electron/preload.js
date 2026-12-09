'use strict';

const { contextBridge, ipcRenderer } = require('electron');

// Desktop identity plus the login call. The page never receives Node APIs.
contextBridge.exposeInMainWorld('garmentDesktop', {
  shell: 'electron',
  localOnly: true,
  login(body) {
    return ipcRenderer.invoke('auth:login', body);
  },
  logout() {
    return ipcRenderer.invoke('auth:logout');
  },
  verify() {
    return ipcRenderer.invoke('auth:verify');
  },
  checkForUpdate() {
    return ipcRenderer.invoke('updates:check');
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
    onUpdated(handler) {
      if (typeof handler !== 'function') return () => {};
      const listener = (_event, snapshot) => handler(snapshot);
      ipcRenderer.on('batch:updated', listener);
      return () => ipcRenderer.removeListener('batch:updated', listener);
    },
  },
});
