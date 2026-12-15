{
  const { element } = KasualPad;

  const WITH_SCHEME = /^[a-z][a-z0-9+.-]*:\/\//i;
  const LOOKS_LIKE_A_HOST = /^[^\s/]+\.[a-z]{2,}(:\d+)?(\/\S*)?$/i;
  const LOOKS_LIKE_A_LOCAL_HOST = /^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(\/\S*)?$/i;

  const TOP = "4vh";
  const STYLE = `
    .panel { width: ${KasualPad.BROWSER_BAR_WIDTH_PX}px; }
    .prompt { padding: 0 28px; font-size: 22px; }
    input {
      all: unset;
      box-sizing: border-box;
      height: 64px;
      padding: 0 28px;
      border-radius: 8px;
      background: #2e3440;
      color: white;
    }
  `;

  const addressOf = (typed) => {
    if (WITH_SCHEME.test(typed)) return typed;
    if (LOOKS_LIKE_A_LOCAL_HOST.test(typed)) return `http://${typed}`;
    return LOOKS_LIKE_A_HOST.test(typed) ? `https://${typed}` : null;
  };

  const tellTheGuess = (address) =>
    browser.runtime.sendMessage({ guessedTheScheme: address }).catch((error) => console.warn(`Guess not told: ${error.message}`));

  const go = async (typed) => {
    const address = addressOf(typed);
    if (!address) {
      browser.runtime.sendMessage({ searchTheWeb: typed }).catch((error) => console.warn(`Search failed: ${error.message}`));
      return;
    }
    if (!WITH_SCHEME.test(typed)) await tellTheGuess(address);
    location.assign(address);
  };

  KasualPad.AddressBar = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #input = element("input", "");

    constructor() {
      const prompt = element("div", "prompt", browser.i18n.getMessage("addressPrompt"));
      this.#chrome.panel.append(this.#input, prompt);
      this.#input.addEventListener("blur", () => this.hide());
    }

    get isShown() {
      return this.#chrome.isShown;
    }

    reveal(text) {
      this.#input.value = text;
      this.#chrome.show();
      return this.#input;
    }

    hide() {
      this.#chrome.hide();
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
