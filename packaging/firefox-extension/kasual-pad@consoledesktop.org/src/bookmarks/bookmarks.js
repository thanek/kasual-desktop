{
  const DISARMS_AFTER_MS = 3000;
  const message = (name) => browser.i18n.getMessage(name);

  const node = (tag, className, text = "") => {
    const created = document.createElement(tag);
    created.className = className;
    created.textContent = text;
    return created;
  };

  const hostOf = (url) => {
    try {
      return new URL(url).host || url;
    } catch {
      return url;
    }
  };

  const linkTo = ({ url, title }) => {
    const link = node("a", "bookmark");
    link.href = url;
    const text = node("span", "text");
    text.append(node("span", "title", title), node("span", "address", hostOf(url)));
    link.append(node("span", "initial", hostOf(url).replace(/^www\./, "").charAt(0)), text);
    return link;
  };

  const disarm = (button) => {
    clearTimeout(button.disarming);
    button.classList.remove("armed");
    button.textContent = message("deleteBookmark");
  };

  const arm = (button) => {
    button.classList.add("armed");
    button.textContent = message("confirmDeleteBookmark");
    button.disarming = setTimeout(() => disarm(button), DISARMS_AFTER_MS);
  };

  const showIfEmpty = () => {
    document.getElementById("empty").hidden = document.getElementById("bookmarks").children.length > 0;
  };

  const removeRow = async (row, url) => {
    await browser.runtime.sendMessage({ removeBookmark: url });
    const next = row.nextElementSibling ?? row.previousElementSibling;
    row.remove();
    next?.querySelector(".bookmark")?.focus();
    showIfEmpty();
  };

  const deleteButtonFor = (row, url) => {
    const button = node("button", "delete", message("deleteBookmark"));
    button.addEventListener("click", () => {
      if (button.classList.contains("armed")) removeRow(row, url);
      else arm(button);
    });
    button.addEventListener("blur", () => disarm(button));
    return button;
  };

  const rowFor = (bookmark) => {
    const row = node("li", "");
    row.append(linkTo(bookmark), deleteButtonFor(row, bookmark.url));
    return row;
  };

  const showTheBookmarks = async () => {
    document.title = message("bookmarks");
    document.getElementById("heading").textContent = message("bookmarks");
    document.getElementById("empty").textContent = message("noBookmarks");
    const bookmarks = await browser.runtime.sendMessage({ listBookmarks: true });
    document.getElementById("bookmarks").replaceChildren(...bookmarks.map(rowFor));
    showIfEmpty();
  };

  const loadInOrder = (tag, files, attach) => files.reduce((loaded, file) => loaded.then(() =>
    new Promise((resolve) => {
      const loader = document.createElement(tag);
      attach(loader, browser.runtime.getURL(file));
      loader.addEventListener("load", resolve);
      loader.addEventListener("error", resolve);
      document.head.append(loader);
    })), Promise.resolve());

  const navigateWithThePad = async () => {
    const scripts = await browser.runtime.sendMessage({ scriptsOfTheWeb: true });
    for (const { css, js } of scripts) {
      await loadInOrder("link", css, (link, url) => Object.assign(link, { rel: "stylesheet", href: url }));
      await loadInOrder("script", js, (script, url) => Object.assign(script, { src: url }));
    }
  };

  showTheBookmarks().then(navigateWithThePad);
}
