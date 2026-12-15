{
  const STORED_UNDER = "bookmarks";
  const FIRST_BOOKMARKS = [{ url: "https://github.com/thanek/kasual-desktop", title: "Kasual Desktop" }];
  const BOOKMARKS_PAGE = browser.runtime.getURL("src/bookmarks/bookmarks.html");

  const read = async () => (await browser.storage.local.get(STORED_UNDER))[STORED_UNDER] ?? FIRST_BOOKMARKS;
  const write = (bookmarks) => browser.storage.local.set({ [STORED_UNDER]: bookmarks });

  const has = async (url) => (await read()).some((bookmark) => bookmark.url === url);

  let wallpaper = null;
  KasualPad.putBehindTheBookmarks = (picture) => {
    wallpaper = picture;
  };

  let lastChange = Promise.resolve();

  const change = (edit) => {
    lastChange = lastChange.catch(() => {}).then(async () => write(edit(await read())));
    return lastChange;
  };

  const findIcon = async (url, iconOfTheTab) => {
    const icon = await KasualPad.findSiteIcon(url, iconOfTheTab).catch(() => null);
    if (icon) {
      await change((bookmarks) =>
        bookmarks.map((bookmark) => (bookmark.url === url ? { ...bookmark, icon } : bookmark)));
    }
    return icon;
  };

  const withBookmark = (bookmarks, { url, title }) =>
    (bookmarks.some((bookmark) => bookmark.url === url) ? bookmarks : [...bookmarks, { url, title: title || url }]);

  const add = async (tab) => {
    await change((bookmarks) => withBookmark(bookmarks, tab));
    findIcon(tab.url, tab.favIconUrl);
  };

  const remove = (url) => change((bookmarks) => bookmarks.filter((bookmark) => bookmark.url !== url));

  const withMoved = (bookmarks, url, step) => {
    const from = bookmarks.findIndex((bookmark) => bookmark.url === url);
    const to = from + step;
    if (from < 0 || to < 0 || to >= bookmarks.length) return bookmarks;
    const moved = [...bookmarks];
    [moved[from], moved[to]] = [moved[to], moved[from]];
    return moved;
  };

  const move = ({ url, step }) => change((bookmarks) => withMoved(bookmarks, url, step));

  const isBlank = (tab) => tab.url === undefined || /^(about|data):/.test(tab.url);

  KasualPad.showBookmarks = async () => {
    for (const tab of await browser.tabs.query({})) {
      if (isBlank(tab)) browser.tabs.update(tab.id, { url: BOOKMARKS_PAGE });
    }
  };

  const ANSWERS = {
    listBookmarks: () => read(),
    wallpaperBehindTheBookmarks: () => Promise.resolve(wallpaper),
    removeBookmark: (url) => remove(url),
    moveBookmark: (request) => move(request),
    findBookmarkIcon: (url) => findIcon(url),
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
