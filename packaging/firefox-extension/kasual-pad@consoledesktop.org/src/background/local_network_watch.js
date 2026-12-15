{
  const FIREFOX_ASKS_WITHIN_MS = 600;
  const LOOPBACK = /^(localhost|.+\.localhost|127(\.\d+){3}|\[?::1\]?)$/i;
  const LOCAL_NETWORK = /^(.+\.local|10(\.\d+){3}|192\.168(\.\d+){2}|172\.(1[6-9]|2\d|3[01])(\.\d+){2}|169\.254(\.\d+){2}|\[?f(e80|[cd][0-9a-f]{2}):.*)$/i;
  const ANYWHERE = { urls: ["<all_urls>", "ws://*/*", "wss://*/*"] };
  const ANY_PAGE = { urls: ["<all_urls>"], types: ["main_frame"] };

  const tabsWithALocalPage = new Set();
  const waiting = new Map();

  const permissionFor = (host) => {
    if (LOOPBACK.test(host)) return "loopback-network";
    return LOCAL_NETWORK.test(host) ? "local-network" : null;
  };

  const isLocal = (host) => permissionFor(host) !== null;
  const hostOf = (url) => new URL(url).hostname;

  const startWatching = ({ requestId, tabId, type, url }) => {
    const kind = permissionFor(hostOf(url));
    if (!kind || type === "main_frame" || tabId < 0 || tabsWithALocalPage.has(tabId)) return;
    waiting.set(requestId, setTimeout(
      () => KasualPad.permissionAsked(tabId, `request ${requestId}`, [kind]), FIREFOX_ASKS_WITHIN_MS));
  };

  const stopWatching = ({ requestId, tabId }) => {
    if (!waiting.has(requestId)) return;
    clearTimeout(waiting.get(requestId));
    waiting.delete(requestId);
    KasualPad.permissionSettled(tabId, `request ${requestId}`);
  };

  const noteWhereThePageIs = ({ tabId, ip, url }) => {
    if (isLocal(hostOf(url)) || (ip && isLocal(ip))) tabsWithALocalPage.add(tabId);
    else tabsWithALocalPage.delete(tabId);
  };

  KasualPad.watchTheLocalNetwork = () => {
    browser.webRequest.onBeforeRequest.addListener(startWatching, ANYWHERE);
    browser.webRequest.onCompleted.addListener(stopWatching, ANYWHERE);
    browser.webRequest.onErrorOccurred.addListener(stopWatching, ANYWHERE);
    browser.webRequest.onResponseStarted.addListener(noteWhereThePageIs, ANY_PAGE);
    browser.tabs.onRemoved.addListener((tabId) => tabsWithALocalPage.delete(tabId));
  };
}
