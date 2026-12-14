{
  const STORED_UNDER = "bookmarks";
  const FIRST_BOOKMARKS = [{ url: "https://github.com/thanek/kasual-desktop", title: "Kasual Desktop" }];
  const BOOKMARKS_PAGE = browser.runtime.getURL("src/bookmarks/bookmarks.html");

  const read = async () => (await browser.storage.local.get(STORED_UNDER))[STORED_UNDER] ?? FIRST_BOOKMARKS;
  const write = (bookmarks) => browser.storage.local.set({ [STORED_UNDER]: bookmarks });

  const has = async (url) => (await read()).some((bookmark) => bookmark.url === url);

  const add = async ({ url, title }) => {
    const bookmarks = await read();
    if (!bookmarks.some((bookmark) => bookmark.url === url)) await write([...bookmarks, { url, title: title || url }]);
  };

  const remove = async (url) => write((await read()).filter((bookmark) => bookmark.url !== url));

  const isBlank = (tab) => tab.url === undefined || /^(about|data):/.test(tab.url);

  KasualPad.showBookmarks = async () => {
    for (const tab of await browser.tabs.query({})) {
      if (isBlank(tab)) browser.tabs.update(tab.id, { url: BOOKMARKS_PAGE });
    }
  };

  const ANSWERS = {
    listBookmarks: () => read(),
    removeBookmark: (url) => remove(url),
    isThisTabBookmarked: (_request, tab) => has(tab.url),
    bookmarkThisTab: (_request, tab) => add(tab),
    unbookmarkThisTab: (_request, tab) => remove(tab.url),
    openBookmarks: (_request, tab) => browser.tabs.update(tab.id, { url: BOOKMARKS_PAGE }),
  };

  browser.runtime.onMessage.addListener((message, sender) => {
    const asked = Object.keys(ANSWERS).find((question) => question in message);
    if (!asked || !sender.tab) return undefined;
    return ANSWERS[asked](message[asked], sender.tab);
  });
}
