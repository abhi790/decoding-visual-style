chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  chrome.downloads.download({ url: msg.url, filename: msg.name, conflictAction: "overwrite" }, () =>
    reply({ error: chrome.runtime.lastError?.message })
  );
  return true;
});
