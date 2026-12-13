{
  globalThis.KasualPad ??= {};

  const loadInOrder = (tag, files, attach) => files.reduce((loaded, file) => loaded.then(() =>
    new Promise((resolve) => {
      const loader = document.createElement(tag);
      attach(loader, browser.runtime.getURL(file));
      loader.addEventListener("load", resolve);
      loader.addEventListener("error", resolve);
      document.head.append(loader);
    })), Promise.resolve());

  KasualPad.navigateTheExtensionPageWithThePad = async () => {
    const scripts = await browser.runtime.sendMessage({ scriptsOfTheWeb: true });
    for (const { css, js } of scripts) {
      await loadInOrder("link", css, (link, url) => Object.assign(link, { rel: "stylesheet", href: url }));
      await loadInOrder("script", js, (script, url) => Object.assign(script, { src: url }));
    }
  };

  KasualPad.node = (tag, className, text = "") => {
    const created = document.createElement(tag);
    created.className = className;
    created.textContent = text;
    return created;
  };

  KasualPad.hostOf = (url) => {
    try {
      return new URL(url).host || url;
    } catch {
      return url;
    }
  };
}
