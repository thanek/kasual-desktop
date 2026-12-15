{
  const { Intent, Cue, Hints, element, glyph } = KasualPad;

  const TOP = "4vh";
  const STYLE = `
    .panel { width: ${KasualPad.BROWSER_BAR_WIDTH_PX}px; }
    .bar { display: flex; align-items: center; gap: 12px; }
    .button {
      flex: none;
      width: 64px;
      height: 64px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      background: #434c5e;
      color: white;
      transition: background 80ms;
    }
    .button svg { width: 32px; height: 32px; }
    .button.lit { color: #ebcb8b; }
    .button.lit path { fill: currentColor; }
    .button.unavailable { opacity: 0.35; }
    .field {
      flex: 1;
      min-width: 0;
      height: 64px;
      border-radius: 32px;
      background: #2e3440;
      display: flex;
      align-items: center;
    }
    .address {
      flex: 1;
      min-width: 0;
      height: 64px;
      padding: 0 28px;
      box-sizing: border-box;
      border-radius: 32px;
      line-height: 64px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      color: #81a1c1;
      transition: background 80ms;
    }
    .host { color: #eceff4; font-weight: bold; }
    .field .button { background: transparent; }
    .button.selected, .field .button.selected, .address.selected, .address.selected .host {
      background: #88c0d0;
      color: #2e3440;
    }
    .below { display: flex; justify-content: space-between; gap: 32px; padding: 0 28px; font-size: 22px; }
    .title { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #81a1c1; }
    .label { flex: none; color: white; font-weight: bold; }
  `;

  const MENU_HINTS = Hints.screen({
    directions: [Intent.LEFT, Intent.RIGHT],
    actions: [Hints.action("A", "select"), Hints.action("B", "close"), Hints.action("START", "menu")],
  });

  const ADDRESS = "address";
  const IN_ORDER = ["back", "forward", "reload", "home", ADDRESS, "clear", "star", "bookmarks"];

  const labelsFor = ({ address, isBookmarked }) => ({
    back: "goBack",
    forward: "goForward",
    reload: "reload",
    home: "homePage",
    [ADDRESS]: address ? "editAddress" : "enterAddress",
    clear: "enterAddress",
    star: isBookmarked ? "removeBookmarkHere" : "addBookmark",
    bookmarks: "bookmarks",
  });

  const addressParts = (url) => {
    const { protocol, host, href } = new URL(url);
    const origin = `${protocol}//${host}`;
    return [
      element("span", "", protocol === "https:" ? "" : `${protocol}//`),
      element("span", "host", host),
      element("span", "", href.slice(origin.length)),
    ];
  };

  const buttonWith = (name) => {
    const button = element("div", "button");
    button.append(glyph(name));
    return button;
  };

  const nodeFor = (name) => (name === ADDRESS ? element("div", "address") : buttonWith(name));

  KasualPad.BrowserMenu = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #feedback;
    #nodes = Object.fromEntries(IN_ORDER.map((name) => [name, nodeFor(name)]));
    #title = element("div", "title");
    #label = element("div", "label");
    #actions = {};
    #labels = {};
    #selected = ADDRESS;

    #intentActions = {
      [Intent.LEFT]: () => this.#move(-1),
      [Intent.RIGHT]: () => this.#move(+1),
      [Intent.SELECT]: () => this.#pick(),
      [Intent.CANCEL]: () => this.close(),
      [Intent.MENU]: () => this.close(),
    };

    constructor(feedback) {
      this.#feedback = feedback;
      const { back, forward, reload, home, address, clear, star, bookmarks } = this.#nodes;
      const field = element("div", "field");
      field.append(address, clear);
      const bar = element("div", "bar");
      bar.append(back, forward, reload, home, field, star, bookmarks);
      const below = element("div", "below");
      below.append(this.#title, this.#label);
      this.#chrome.panel.append(bar, below);
    }

    get isOpen() {
      return this.#chrome.isShown;
    }

    hints() {
      return MENU_HINTS;
    }

    open({ address, isBookmarked, actions }) {
      this.#actions = actions;
      this.#labels = labelsFor({ address, isBookmarked });
      this.#selected = ADDRESS;
      this.#title.textContent = document.title;
      this.#nodes[ADDRESS].replaceChildren(
        ...(address ? addressParts(address) : [browser.i18n.getMessage("addressPrompt")]));
      this.#nodes.star.classList.toggle("lit", isBookmarked);
      this.#render();
      this.#chrome.show();
      this.#feedback.play(Cue.POPUP_OPEN);
    }

    close() {
      this.#chrome.hide();
      this.#feedback.play(Cue.POPUP_CLOSE);
    }

    handle(intent) {
      this.#intentActions[intent]?.();
    }

    #move(step) {
      const available = IN_ORDER.filter((name) => this.#actions[name]);
      const next = available[available.indexOf(this.#selected) + step];
      if (!next) return;
      this.#selected = next;
      this.#feedback.play(Cue.CURSOR);
      this.#render();
    }

    #pick() {
      this.#feedback.play(Cue.SELECT);
      this.#chrome.hide();
      this.#actions[this.#selected]();
    }

    #render() {
      for (const [name, node] of Object.entries(this.#nodes)) {
        node.classList.toggle("selected", name === this.#selected);
        node.classList.toggle("unavailable", !this.#actions[name]);
      }
      this.#label.textContent = browser.i18n.getMessage(this.#labels[this.#selected]);
    }
  };
}
