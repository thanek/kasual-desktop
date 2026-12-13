{
  const hostOfTab = new Map();

  browser.runtime.onMessage.addListener(({ arrivedAt }, sender) => {
    if (arrivedAt === undefined || !sender.tab || sender.frameId !== 0) return undefined;
    const isNewHost = hostOfTab.get(sender.tab.id) !== arrivedAt;
    hostOfTab.set(sender.tab.id, arrivedAt);
    return Promise.resolve({ isNewHost });
  });

  browser.tabs.onRemoved.addListener((tabId) => hostOfTab.delete(tabId));
}
