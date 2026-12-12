// No fetch handler and no caching: vehicle data and commands always require the local server.
self.addEventListener('install',()=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
