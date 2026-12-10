{
  const TEST_PAGE = "http://127.0.0.1/*";
  const SITE_ADAPTERS = "src/sites/";
  const TEST_PAGE_ADAPTER = "src/sites/test_page.js";

  const EXTENSION_ROOT = browser.runtime.getURL("/");

  const relativeToTheExtension = (file) => new URL(file, EXTENSION_ROOT).href.slice(EXTENSION_ROOT.length);
  const withoutSiteAdapters = (files) =>
    files.map(relativeToTheExtension).filter((file) => !file.startsWith(SITE_ADAPTERS));
  const asFiles = (files) => files.map((file) => ({ file }));

  const withTheTestPageAdapter = (files) => {
    const shared = withoutSiteAdapters(files);
    return shared.length < files.length ? [...shared, TEST_PAGE_ADAPTER] : shared;
  };

  const testPageContentScripts = () =>
    browser.runtime.getManifest().content_scripts.map(({ css, js, run_at: runAt }) => ({
      matches: [TEST_PAGE],
      runAt,
      css: asFiles(withoutSiteAdapters(css ?? [])),
      js: asFiles(withTheTestPageAdapter(js)),
    }));

  const registerTheTestPage = () =>
    Promise.all(testPageContentScripts().map((script) => browser.contentScripts.register(script)));

  const reloadTheOpenTestPages = async () => {
    for (const { id } of await browser.tabs.query({ url: TEST_PAGE })) browser.tabs.reload(id);
  };

  let registration = null;

  KasualPad.serveTheTestPage = () => {
    registration ??= registerTheTestPage().then(reloadTheOpenTestPages);
    return registration;
  };
}
