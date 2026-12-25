// Replaces myMPD's service worker, which would keep showing a cached copy of
// the player after logout. It clears the old cache, then removes itself.
self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', (event) => {
    event.waitUntil((async () => {
        const names = (await caches.keys()).filter((name) => name.startsWith('myMPD-cache-'));
        await Promise.all(names.map((name) => caches.delete(name)));
        await self.registration.unregister();
        // Reload only after clearing a cache; myMPD registers this file on every
        // page load, so reloading each time would never stop.
        if (names.length > 0) {
            const pages = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
            await Promise.all(pages.map((page) => page.navigate(page.url).catch(() => {})));
        }
    })());
});
