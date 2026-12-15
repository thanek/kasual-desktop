{
  const { node, hostOf } = KasualPad;
  const DISARMS_AFTER_MS = 3000;
  const UP = -1;
  const DOWN = +1;
  const message = (name) => browser.i18n.getMessage(name);

  const ask = (question) => browser.runtime.sendMessage(question);
  const list = document.getElementById("bookmarks");

  const initialOf = (url) => node("span", "initial", hostOf(url).replace(/^www\./, "").charAt(0));

  const pictureOf = (icon) => {
    const picture = node("img", "");
    picture.alt = "";
    picture.src = icon;
    const plate = node("span", "icon");
    plate.append(picture);
    return plate;
  };

  const replaceOnceFound = async (initial, url) => {
    const icon = await ask({ findBookmarkIcon: url }).catch(() => null);
    if (icon) initial.replaceWith(pictureOf(icon));
  };

  const markOf = ({ url, icon }) => {
    if (icon) return pictureOf(icon);
    const initial = initialOf(url);
    replaceOnceFound(initial, url);
    return initial;
  };

  const linkTo = ({ url, title, icon }) => {
    const link = node("a", "bookmark");
    link.href = url;
    const text = node("span", "text");
    text.append(node("span", "title", title), node("span", "address", hostOf(url)));
    link.append(markOf({ url, icon }), text);
    return link;
  };

  const glyphButton = (className, glyph, label) => {
    const button = node("button", className);
    button.setAttribute("aria-label", label);
    button.append(node("span", `glyph ${glyph}`));
    return button;
  };

  const disarm = (button) => {
    clearTimeout(button.disarming);
    button.classList.remove("armed");
    button.replaceChildren(node("span", "glyph trash"));
  };

  const arm = (button) => {
    button.classList.add("armed");
    button.textContent = message("confirmDeleteBookmark");
    button.disarming = setTimeout(() => disarm(button), DISARMS_AFTER_MS);
  };

  const showIfEmpty = () => {
    document.getElementById("empty").hidden = list.children.length > 0;
  };

  const moveButtonsOf = (row) => ({ up: row.querySelector(".move-up"), down: row.querySelector(".move-down") });

  const focusInstead = (button) => {
    button.disabled = false;
    button.focus();
  };

  const keepFocusOffTheEdge = (row) => {
    const { up, down } = moveButtonsOf(row);
    if (document.activeElement === up && !row.previousElementSibling) focusInstead(down);
    if (document.activeElement === down && !row.nextElementSibling) focusInstead(up);
  };

  const allowOnlyPossibleMoves = () => {
    for (const row of list.children) {
      const { up, down } = moveButtonsOf(row);
      up.disabled = !row.previousElementSibling;
      down.disabled = !row.nextElementSibling;
    }
  };

  const swapWithNeighbour = (row, step) => {
    if (step === UP) row.after(row.previousElementSibling);
    else row.before(row.nextElementSibling);
  };

  const moveRow = (row, url, step) => {
    ask({ moveBookmark: { url, step } });
    swapWithNeighbour(row, step);
    keepFocusOffTheEdge(row);
    allowOnlyPossibleMoves();
    row.scrollIntoView({ block: "nearest", behavior: "instant" });
  };

  const moveButtonFor = (row, url, step) => {
    const button = step === UP
      ? glyphButton("move-up", "arrow-up", message("moveBookmarkUp"))
      : glyphButton("move-down", "arrow-down", message("moveBookmarkDown"));
    button.addEventListener("click", () => moveRow(row, url, step));
    return button;
  };

  const removeRow = async (row, url) => {
    await ask({ removeBookmark: url });
    const next = row.nextElementSibling ?? row.previousElementSibling;
    row.remove();
    allowOnlyPossibleMoves();
    next?.querySelector(".bookmark")?.focus();
    showIfEmpty();
  };

  const deleteButtonFor = (row, url) => {
    const button = glyphButton("delete", "trash", message("deleteBookmark"));
    button.addEventListener("click", () => {
      if (button.classList.contains("armed")) removeRow(row, url);
      else arm(button);
    });
    button.addEventListener("blur", () => disarm(button));
    return button;
  };

  const rowFor = (bookmark) => {
    const row = node("li", "");
    const { url } = bookmark;
    row.append(
      linkTo(bookmark), moveButtonFor(row, url, UP), moveButtonFor(row, url, DOWN), deleteButtonFor(row, url));
    return row;
  };

  const hangTheWallpaper = async () => {
    const wallpaper = await ask({ wallpaperBehindTheBookmarks: true });
    if (!wallpaper) return;
    document.body.style.setProperty("--wallpaper", `url("${wallpaper}")`);
    document.body.classList.add("with-wallpaper");
  };

  const showTheBookmarks = async () => {
    document.title = message("bookmarks");
    document.getElementById("heading").textContent = message("bookmarks");
    document.getElementById("empty").textContent = message("noBookmarks");
    const bookmarks = await ask({ listBookmarks: true });
    list.replaceChildren(...bookmarks.map(rowFor));
    allowOnlyPossibleMoves();
    showIfEmpty();
  };

  hangTheWallpaper();
  showTheBookmarks().then(KasualPad.navigateTheExtensionPageWithThePad);
}
