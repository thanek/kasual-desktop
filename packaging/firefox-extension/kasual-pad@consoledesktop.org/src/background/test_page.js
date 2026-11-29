{
  const TEST_PAGE = "http://127.0.0.1/*";
  const SITE_ADAPTERS = "src/sites/";
  const TEST_PAGE_ADAPTER = "src/sites/test_page.js";

  const EXTENSION_ROOT = browser.runtime.getURL("/");

  const relativeToTheExtension = (file) => new URL(file, EXTENSION_ROOT).href.slice(EXTENSION_ROOT.length);
  const withoutSiteAdapters = (files) =>
    files.map(relativeToTheExtension).filter((file) => !file.startsWith(SITE_ADAPTERS));
  const asFiles = (files) => files.map((file) => ({ file }));

  const testPageContentScript = () => {
    const [{ css, js, run_at: runAt }] = browser.runtime.getManifest().content_scripts;
    return {
      matches: [TEST_PAGE],
      runAt,
      css: asFiles(withoutSiteAdapters(css)),
      js: asFiles([...withoutSiteAdapters(js), TEST_PAGE_ADAPTER]),
    };
  };

  const reloadTheOpenTestPages = async () => {
    for (const { id } of await browser.tabs.query({ url: TEST_PAGE })) browser.tabs.reload(id);
  };

  let registration = null;

  KasualPad.serveTheTestPage = () => {
    registration ??= browser.contentScripts.register(testPageContentScript()).then(reloadTheOpenTestPages);
    return registration;
  };
}
