'use strict';

const { contextBridge, ipcRenderer } = require('electron');

// Desktop identity plus the login call. The page never receives Node APIs.
contextBridge.exposeInMainWorld('garmentDesktop', {
  shell: 'electron',
  localOnly: true,
  login(body) {
    return ipcRenderer.invoke('auth:login', body);
  },
});
