chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  (async () => {
    try {
      // Firefox refuses data: URLs in downloads; Chrome's service worker has no createObjectURL.
      let url = msg.url;
      if (URL.createObjectURL) {
        url = URL.createObjectURL(await (await fetch(msg.url)).blob());
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      }
      chrome.downloads.download({ url, filename: msg.name, conflictAction: "overwrite" }, () =>
        reply({ error: chrome.runtime.lastError?.message })
      );
    } catch (e) {
      reply({ error: e.message });
    }
  })();
  return true;
});
