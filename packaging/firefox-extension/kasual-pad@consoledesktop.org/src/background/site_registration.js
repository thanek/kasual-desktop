{
  const SITE_FILES = "src/sites/";
  const EXTENSION_ROOT = browser.runtime.getURL("/");
  const DOCUMENT_START = "document_start";

  const TEST_PAGE_HOST = "127.0.0.1";
  const PRIME_VIDEO_HOST = "www.primevideo.com";
  const APPLE_TV_HOST = "tv.apple.com";
  const HBO_MAX_HOST = "www.hbomax.com";
  const CANAL_PLUS_HOST = "www.canalplus.com";
  const DISNEY_PLUS_HOST = "www.disneyplus.com";
  const YOUTUBE_FOR_TVS = "*://www.youtube.com/tv*";
  const HOSTS_WITH_THEIR_OWN_ADAPTER = [
    "www.netflix.com",
    PRIME_VIDEO_HOST,
    APPLE_TV_HOST,
    HBO_MAX_HOST,
    CANAL_PLUS_HOST,
    DISNEY_PLUS_HOST,
    TEST_PAGE_HOST,
  ];

  const everyPageOn = (host) => `*://${host}/*`;

  const TEST_PAGE = {
    matches: [`http://${TEST_PAGE_HOST}/*`],
    allFrames: false,
    start: { css: ["src/sites/tv_layout.css"], js: ["src/sites/tv_layout.js"] },
    idle: { css: [], js: ["src/sites/test_page.js"] },
  };

  const SCRIPTS_OF_ANY_WEB_SITE = [
    "src/focus_ring.js",
    "src/frame_handover.js",
    "src/page_sections.js",
    "src/player_buttons.js",
    "src/video_player.js",
    "src/web_site.js",
  ];

  const THE_WEB = {
    matches: ["<all_urls>"],
    excludeMatches: [...HOSTS_WITH_THEIR_OWN_ADAPTER.map(everyPageOn), YOUTUBE_FOR_TVS],
    allFrames: true,
    start: { css: [], js: ["src/sites/web_layout.js"] },
    idle: { css: [], js: [...SCRIPTS_OF_ANY_WEB_SITE, "src/sites/web.js"] },
  };

  const streamingSite = (host, recipe, { atTheStart = [] } = {}) => ({
    matches: [everyPageOn(host)],
    allFrames: true,
    start: { css: [`src/sites/${recipe}.css`], js: ["src/sites/web_layout.js", ...atTheStart] },
    idle: { css: [], js: [...SCRIPTS_OF_ANY_WEB_SITE, "src/arrival.js", "src/streaming_site.js", `src/sites/${recipe}.js`] },
  });

  const STREAMING_SITES = new Map([
    [PRIME_VIDEO_HOST, streamingSite(PRIME_VIDEO_HOST, "prime_video")],
    [APPLE_TV_HOST, streamingSite(APPLE_TV_HOST, "apple_tv", {
      atTheStart: ["src/sites/apple_tv_home_page.js"],
    })],
    [HBO_MAX_HOST, streamingSite(HBO_MAX_HOST, "hbo_max")],
    [CANAL_PLUS_HOST, streamingSite(CANAL_PLUS_HOST, "canal_plus")],
    [DISNEY_PLUS_HOST, streamingSite(DISNEY_PLUS_HOST, "disney_plus")],
  ]);

  const YOUTUBE = {
    matches: [YOUTUBE_FOR_TVS],
    allFrames: false,
    start: { css: [], js: ["src/sites/youtube_ads.js"] },
    idle: { css: [], js: ["src/sites/youtube.js"] },
  };

  const isYouTubeForTvs = ({ hostname, pathname }) => hostname === "www.youtube.com" && pathname.startsWith("/tv");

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

  const siteAt = (url) => {
    const address = new URL(url);
    if (isYouTubeForTvs(address)) return YOUTUBE;
    const { hostname } = address;
    if (STREAMING_SITES.has(hostname)) return STREAMING_SITES.get(hostname);
    return HOSTS_WITH_THEIR_OWN_ADAPTER.includes(hostname) ? null : THE_WEB;
  };

  const isLoaded = (tab) => tab.status === "complete";

  const takeTheLoadedPage = async (tab) => {
    const site = siteAt(tab.url);
    if (site === null) return;
    const [navigates] = await browser.tabs.executeScript(tab.id, { code: PAGE_NAVIGATES_WITH_THE_PAD });
    if (!navigates) await injectInto(tab.id, site);
  };

  const takeEveryLoadedPage = async () => {
    const take = (tab) => takeTheLoadedPage(tab).catch(() => {});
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
    theWeb ??= Promise.all([THE_WEB, YOUTUBE, ...STREAMING_SITES.values()].map(register)).then(takeEveryLoadedPage);
    return theWeb;
  };
}
