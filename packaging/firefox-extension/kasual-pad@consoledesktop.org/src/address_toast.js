{
  const TOP = "3vh";
  const SHOWN_FOR_MS = 2500;
  const FADE_MS = 300;
  const STYLE = `
    .panel {
      width: auto;
      max-width: 960px;
      padding: 12px 28px;
      border-radius: 999px;
      color: #eceff4;
      font-weight: bold;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      transition: opacity 300ms;
    }
    .panel.fading { opacity: 0; }
  `;

  KasualPad.AddressToast = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #shownHost = null;
    #hideTimer = null;

    follow(isCovered) {
      const { host } = location;
      if (isCovered) this.#chrome.hide();
      if (host === this.#shownHost || !host) return;
      this.#shownHost = host;
      browser.runtime.sendMessage({ arrivedAt: host })
        .then((reply) => reply?.isNewHost && !isCovered && !KasualPad.isAnExtensionPage && this.#show(host))
        .catch(() => {});
    }

    say(text) {
      this.#show(text);
    }

    #show(text) {
      clearTimeout(this.#hideTimer);
      this.#chrome.panel.textContent = text;
      this.#chrome.panel.classList.remove("fading");
      this.#chrome.show();
      this.#hideTimer = setTimeout(() => {
        this.#chrome.panel.classList.add("fading");
        this.#hideTimer = setTimeout(() => this.#chrome.hide(), FADE_MS);
      }, SHOWN_FOR_MS);
    }
  };
}
