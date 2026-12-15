{
  const HOST = "org.consoledesktop.kasual_desktop";
  const kasualDesktop = { holdsThePad: false, feedsThePad: false, padFamily: null, hintBarMargin: null };

  const tellEveryTab = async (message) => {
    browser.runtime.sendMessage(message).catch(() => {});
    const tabs = await browser.tabs.query({});
    for (const { id } of tabs) {
      browser.tabs.sendMessage(id, message).catch(() => {});
    }
  };

  const follow = (change) => {
    Object.assign(kasualDesktop, change);
    tellEveryTab({ kasualDesktop });
  };

  const port = browser.runtime.connectNative(HOST);
  KasualPad.tellTheBridge = (message) => port.postMessage(message);
  port.onMessage.addListener(({ padFrame, testApi, browseTheWeb, showBookmarks, wallpaper, ...change }) => {
    if (testApi) KasualPad.serveTheTestPage();
    else if (browseTheWeb) KasualPad.browseTheWeb();
    else if (wallpaper) KasualPad.putBehindTheBookmarks(wallpaper);
    else if (showBookmarks) KasualPad.showBookmarks();
    else if (padFrame) tellEveryTab({ padFrame });
    else follow(change);
  });
  port.onDisconnect.addListener(({ error }) => {
    console.warn(`Kasual Desktop bridge gone: ${error?.message ?? "closed"}`);
    follow({ holdsThePad: false, feedsThePad: false });
  });

  browser.runtime.onMessage.addListener(({ askKasualDesktop, hints, keysUsed }) => {
    if (hints !== undefined) port.postMessage(hints ? { showHints: hints } : { hideHints: true });
    if (keysUsed) port.postMessage({ keysUsed });
    if (!askKasualDesktop) return undefined;
    return Promise.resolve({ kasualDesktop });
  });
}
