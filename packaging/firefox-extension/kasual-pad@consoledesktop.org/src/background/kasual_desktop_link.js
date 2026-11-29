{
  const HOST = "org.consoledesktop.kasual_desktop";
  const kasualDesktop = { holdsThePad: false, feedsThePad: false, padFamily: "xbox", hintBarMargin: null };

  const tellEveryTab = async (message) => {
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
  port.onMessage.addListener(({ padFrame, ...change }) => {
    if (padFrame) tellEveryTab({ padFrame });
    else follow(change);
  });
  port.onDisconnect.addListener(({ error }) => {
    console.warn(`Kasual Desktop bridge gone: ${error?.message ?? "closed"}`);
    follow({ holdsThePad: false, feedsThePad: false });
  });

  browser.runtime.onMessage.addListener(({ askKasualDesktop }) => {
    if (!askKasualDesktop) return undefined;
    return Promise.resolve({ kasualDesktop });
  });
}
