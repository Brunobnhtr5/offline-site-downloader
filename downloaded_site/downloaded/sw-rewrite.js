// Service worker to rewrite certain external requests to local cached copies
self.addEventListener('install', event => {
  self.skipWaiting();
});

self.addEventListener('activate', event => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', event => {
  try {
    const url = new URL(event.request.url);

    // Intercept requests to loginsignup-widget-assets.s3.amazonaws.com and serve local copy
    if (url.hostname === 'loginsignup-widget-assets.s3.amazonaws.com') {
      const localPath = '/_external/loginsignup-widget-assets.s3.amazonaws.com' + url.pathname;
      event.respondWith(
        fetch(localPath).catch(() => fetch(event.request))
      );
      return;
    }

    // Optionally add other host mappings here

  } catch (e) {
    // If anything fails, let the request proceed normally
  }
});
