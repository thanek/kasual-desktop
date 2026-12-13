{
  const { node, hostOf } = KasualPad;
  const message = (name, substitutions) => browser.i18n.getMessage(name, substitutions);

  const asked = new URLSearchParams(location.search);
  const failed = asked.get("url") ?? "";
  const kind = asked.get("kind") ?? "unreachable";
  const plainVersion = failed.replace(/^https:/, "http:");

  const wayOut = (label, run) => {
    const button = node("button", "", message(label));
    button.addEventListener("click", run);
    return button;
  };

  const waysOut = () => [
    ...(plainVersion !== failed && kind !== "notFound"
      ? [wayOut("openWithoutEncryption", () => location.replace(plainVersion))] : []),
    wayOut("tryAgain", () => location.replace(failed)),
    ...(history.length > 1 ? [wayOut("goBack", () => history.back())] : []),
    wayOut("bookmarks", () => browser.runtime.sendMessage({ openBookmarks: true })),
  ];

  const explainTheFailure = () => {
    document.title = message("pageNotOpened");
    document.getElementById("heading").textContent = message("pageNotOpened");
    document.getElementById("explanation").textContent = message(`${kind}Explained`, [hostOf(failed)]);
    document.getElementById("address").textContent = failed;
    document.getElementById("ways-out").replaceChildren(...waysOut());
  };

  explainTheFailure();
  KasualPad.navigateTheExtensionPageWithThePad();
}
