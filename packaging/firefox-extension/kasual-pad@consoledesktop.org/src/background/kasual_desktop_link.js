{
  const HOST = "org.consoledesktop.kasual_desktop";
  const kasualDesktop = { holdsThePad: false, padFamily: "xbox" };

  const tellEveryTab = async () => {
    const tabs = await browser.tabs.query({});
    for (const { id } of tabs) {
      browser.tabs.sendMessage(id, { kasualDesktop }).catch(() => {});
    }
  };

  const follow = (change) => {
    Object.assign(kasualDesktop, change);
    tellEveryTab();
  };

  const port = browser.runtime.connectNative(HOST);
  port.onMessage.addListener(follow);
  port.onDisconnect.addListener(({ error }) => {
    console.warn(`Kasual Desktop bridge gone: ${error?.message ?? "closed"}`);
    follow({ holdsThePad: false });
  });

  browser.runtime.onMessage.addListener(({ askKasualDesktop }) => {
    if (!askKasualDesktop) return undefined;
    return Promise.resolve({ kasualDesktop });
  });
}
