// The phone's app opens while the computer is off (PH4, ADR 0323). This only reads what the app
// put aside (src/phone/kept.ts): the page and its files, never an answer of the API. With the
// computer on, the page is always the computer's.
const WAIT_MS = 3000;
// When the page was last asked for and the computer was silent: the app's first question is then
// answered at once, and does not wait for the same silence again.
let silent = -Infinity;

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

async function page(request) {
  const kept = await caches.match('/');
  if (kept === undefined) return fetch(request);
  // A computer that sleeps answers nothing at all; one whose ChartLab is closed, 502 (the private
  // network's own answer).
  const late = new Promise((resolve) => setTimeout(resolve, WAIT_MS));
  const answer = await Promise.race([fetch(request).catch(() => undefined), late]);
  if (answer !== undefined && answer.status !== 502) return answer;
  silent = Date.now();
  return kept;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const { origin, pathname } = new URL(request.url);
  if (request.method !== 'GET' || origin !== self.location.origin) return;
  if (request.mode === 'navigate') {
    if (pathname === '/') event.respondWith(page(request));
  } else if (pathname === '/api/health') {
    if (Date.now() - silent < WAIT_MS) event.respondWith(Response.error());
  } else if (pathname.startsWith('/assets/')) {
    // A file's name holds its content: the answer's `Vary` (the page's requests differ from the one
    // that kept it) changes nothing.
    const kept = caches.match(request, { ignoreVary: true });
    event.respondWith(kept.then((file) => file ?? fetch(request)));
  }
});
