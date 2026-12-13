{
  const { element, ABOVE_EVERYTHING } = KasualPad;

  const DESIGNED_FOR_LAYOUT_WIDTH_PX = 1440;
  const WITH_SCHEME = /^[a-z][a-z0-9+.-]*:\/\//i;
  const LOOKS_LIKE_A_HOST = /^[^\s/]+\.[a-z]{2,}(:\d+)?(\/\S*)?$/i;
  const LOOKS_LIKE_A_LOCAL_HOST = /^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(\/\S*)?$/i;

  const STYLE = `
    :host {
      all: initial;
      position: fixed;
      top: 30vh;
      left: 0;
      right: 0;
      display: flex;
      justify-content: center;
      pointer-events: none;
      z-index: ${ABOVE_EVERYTHING};
      font: 26px system-ui, sans-serif;
    }
    .panel {
      width: 960px;
      padding: 20px;
      border-radius: 24px;
      background: rgba(46, 52, 64, 0.95);
      box-shadow: 0 12px 48px rgba(0, 0, 0, 0.6);
      display: flex;
      flex-direction: column;
      gap: 12px;
      color: #d8dee9;
    }
    input {
      all: unset;
      box-sizing: border-box;
      height: 64px;
      padding: 0 20px;
      border-radius: 12px;
      background: #2e3440;
      color: white;
    }
  `;

  const addressOf = (typed) => {
    if (WITH_SCHEME.test(typed)) return typed;
    if (LOOKS_LIKE_A_LOCAL_HOST.test(typed)) return `http://${typed}`;
    return LOOKS_LIKE_A_HOST.test(typed) ? `https://${typed}` : null;
  };

  const go = (typed) => {
    const address = addressOf(typed);
    if (address) location.assign(address);
    else browser.runtime.sendMessage({ searchTheWeb: typed }).catch((error) => console.warn(`Search failed: ${error.message}`));
  };

  KasualPad.AddressBar = class {
    #host = element("div", "");
    #panel = element("div", "panel");
    #input = element("input", "");

    constructor() {
      const prompt = element("div", "", browser.i18n.getMessage("addressPrompt"));
      this.#panel.append(prompt, this.#input);
      this.#host.attachShadow({ mode: "closed" }).append(element("style", "", STYLE), this.#panel);
      this.#input.addEventListener("blur", () => this.hide());
    }

    get isShown() {
      return this.#host.isConnected;
    }

    reveal() {
      this.#input.value = "";
      this.#panel.style.zoom = Math.min(1, innerWidth / DESIGNED_FOR_LAYOUT_WIDTH_PX);
      KasualPad.keepInOverlayRoot(this.#host);
      return this.#input;
    }

    hide() {
      this.#host.remove();
    }

    owns(input) {
      return input === this.#input;
    }

    goWhereTyped() {
      const typed = this.#input.value.trim();
      this.hide();
      if (typed) go(typed);
    }
  };
}
