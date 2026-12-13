{
  const ERROR_PAGE = browser.runtime.getURL("src/net_error/net_error.html");
  const UNKNOWN_HOST = 0x804b001e;
  const UNREACHABLE = new Set([
    0x804b000d,
    0x804b000e,
    0x804b0010,
    0x804b0014,
    0x804b002a,
    0x804b0047,
    0x804b0048,
  ]);
  const SECURITY_MODULE = 0x805a;
  const TOP_FRAME = 0;

  const secureGuesses = new Map();
  const failures = new Map();

  const codeOf = (error) => Number(/\d+$/.exec(error)?.[0]);

  const kindOf = (code) => {
    if (code === UNKNOWN_HOST) return "notFound";
    if (code >>> 16 === SECURITY_MODULE) return "insecure";
    return UNREACHABLE.has(code) ? "unreachable" : null;
  };

  const fallsBackToPlain = (tabId, url, kind) =>
    secureGuesses.get(tabId) === url && url.startsWith("https:") && kind !== "notFound";

  const pageAbout = (url, kind) => `${ERROR_PAGE}?${new URLSearchParams({ url, kind })}`;

  const wayOutOf = (tabId, url, kind) =>
    fallsBackToPlain(tabId, url, kind) ? url.replace(/^https:/, "http:") : pageAbout(url, kind);

  browser.webNavigation.onErrorOccurred.addListener(({ tabId, frameId, url, error }) => {
    if (frameId !== TOP_FRAME) return;
    const kind = kindOf(codeOf(error));
    if (kind) failures.set(tabId, { url, wayOut: wayOutOf(tabId, url, kind) });
  });

  browser.webNavigation.onCommitted.addListener(({ tabId, frameId, url }) => {
    if (frameId !== TOP_FRAME) return;
    const failure = failures.get(tabId);
    failures.delete(tabId);
    secureGuesses.delete(tabId);
    if (failure?.url === url) browser.tabs.update(tabId, { url: failure.wayOut, loadReplace: true });
  });

  browser.runtime.onMessage.addListener((message, sender) => {
    if (!("guessedTheScheme" in message) || !sender.tab) return undefined;
    secureGuesses.set(sender.tab.id, message.guessedTheScheme);
    return Promise.resolve();
  });
}
