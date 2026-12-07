'use strict';

const net = require('net');

function canListen(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const server = net.createServer();
    server.unref();
    server.once('error', () => resolve(false));
    server.listen(port, host, () => {
      server.close(() => resolve(true));
    });
  });
}

async function findFreePort(preferred = 8765, maxTries = 40) {
  const start = Number(process.env.GARMENT_PORT || preferred);
  for (let i = 0; i < maxTries; i += 1) {
    const port = start + i;
    if (port > 65535) break;
    // eslint-disable-next-line no-await-in-loop
    if (await canListen(port)) return port;
  }
  throw new Error(`无法在 ${start} 起找到空闲本机端口`);
}

module.exports = { canListen, findFreePort };
