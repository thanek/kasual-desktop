{
  const SITE_FILES = "src/sites/";
  const EXTENSION_ROOT = browser.runtime.getURL("/");
  const DOCUMENT_START = "document_start";

  const TEST_PAGE_HOST = "127.0.0.1";
  const HOSTS_WITH_THEIR_OWN_ADAPTER = ["www.netflix.com", TEST_PAGE_HOST];

  const everyPageOn = (host) => `*://${host}/*`;

  const TEST_PAGE = {
    matches: [`http://${TEST_PAGE_HOST}/*`],
    allFrames: false,
    start: { css: ["src/sites/tv_layout.css"], js: ["src/sites/tv_layout.js"] },
    idle: { css: [], js: ["src/sites/test_page.js"] },
  };

  const THE_WEB = {
    matches: ["<all_urls>"],
    excludeMatches: HOSTS_WITH_THEIR_OWN_ADAPTER.map(everyPageOn),
    allFrames: true,
    start: { css: [], js: ["src/sites/web_layout.js", "src/permission_watch.js"] },
    idle: {
      css: [],
      js: [
        "src/chrome_panel.js",
        "src/glyphs.js",
        "src/address_bar.js",
        "src/browser_menu.js",
        "src/address_toast.js",
        "src/focus_ring.js",
        "src/frame_handover.js",
        "src/page_sections.js",
        "src/password_watch.js",
        "src/yes_no_question.js",
        "src/password_question.js",
        "src/permission_question.js",
        "src/sites/web.js",
      ],
    },
  };

  const relativeToTheExtension = (file) => new URL(file, EXTENSION_ROOT).href.slice(EXTENSION_ROOT.length);
  const shared = (files) => (files ?? []).map(relativeToTheExtension).filter((file) => !file.startsWith(SITE_FILES));
  const asFiles = (files) => files.map((file) => ({ file }));

  const scriptsOf = (site) =>
    browser.runtime.getManifest().content_scripts.map(({ css, js, run_at: runAt }) => {
      const own = runAt === DOCUMENT_START ? site.start : site.idle;
      return { runAt, css: [...shared(css), ...own.css], js: [...shared(js), ...own.js] };
    });

  const register = (site) => Promise.all(scriptsOf(site).map(({ runAt, css, js }) =>
    browser.contentScripts.register({
      matches: site.matches,
      ...(site.excludeMatches && { excludeMatches: site.excludeMatches }),
      allFrames: site.allFrames,
      runAt,
      css: asFiles(css),
      js: asFiles(js),
    })));

  const PAGE_NAVIGATES_WITH_THE_PAD = "globalThis.KasualPad?.navigatesWithThePad === true";

  const reloadTheOpenPages = async (site) => {
    for (const { id } of await browser.tabs.query({ url: site.matches })) browser.tabs.reload(id);
  };

  const RAN_BUT_ITS_LAST_VALUE_DOES_NOT_TRAVEL = /non-structured-clonable/;

  const injectSequentially = async (tabId, inject, files) => {
    for (const file of files) {
      await inject(tabId, { file }).catch((error) => {
        if (!RAN_BUT_ITS_LAST_VALUE_DOES_NOT_TRAVEL.test(error.message)) throw error;
      });
    }
  };

  const injectInto = async (tabId, site) => {
    for (const { css, js } of scriptsOf(site)) {
      await injectSequentially(tabId, browser.tabs.insertCSS, css);
      await injectSequentially(tabId, browser.tabs.executeScript, js);
    }
  };

  const hasItsOwnAdapter = (url) => HOSTS_WITH_THEIR_OWN_ADAPTER.includes(new URL(url).hostname);

  const isLoaded = (tab) => tab.status === "complete";

  const takeTheLoadedPage = async (tab, site) => {
    if (hasItsOwnAdapter(tab.url)) return;
    const [navigates] = await browser.tabs.executeScript(tab.id, { code: PAGE_NAVIGATES_WITH_THE_PAD });
    if (!navigates) await injectInto(tab.id, site);
  };

  const takeEveryLoadedPage = async (site) => {
    const take = (tab) => takeTheLoadedPage(tab, site).catch(() => {});
    browser.tabs.onUpdated.addListener((_tabId, _change, tab) => {
      if (isLoaded(tab)) take(tab);
    }, { properties: ["status"] });
    for (const tab of await browser.tabs.query({})) {
      if (isLoaded(tab)) take(tab);
    }
  };

  let testPage = null;
  let theWeb = null;

  KasualPad.serveTheTestPage = () => {
    testPage ??= register(TEST_PAGE).then(() => reloadTheOpenPages(TEST_PAGE));
    return testPage;
  };

  browser.runtime.onMessage.addListener(({ scriptsOfTheWeb }) => {
    if (!scriptsOfTheWeb) return undefined;
    return Promise.resolve(scriptsOf(THE_WEB));
  });

  KasualPad.browseTheWeb = () => {
    if (theWeb === null) KasualPad.watchTheLocalNetwork();
    theWeb ??= register(THE_WEB).then(() => takeEveryLoadedPage(THE_WEB));
    return theWeb;
  };
}
