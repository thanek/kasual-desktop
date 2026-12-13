browser.runtime.onMessage.addListener(({ searchTheWeb }, sender) => {
  if (searchTheWeb === undefined || !sender.tab) return undefined;
  return browser.search.search({ query: searchTheWeb, tabId: sender.tab.id });
});
