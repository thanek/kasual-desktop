{
  const { Intent, Cue, Hints, element } = KasualPad;

  const TOP = "4vh";
  const STYLE = `
    .title {
      font-weight: bold;
      color: white;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .address {
      font-size: 20px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      color: #81a1c1;
    }
    .host { color: #eceff4; font-weight: bold; }
    .items { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
    .item {
      height: 60px;
      padding: 0 20px;
      border-radius: 12px;
      background: #434c5e;
      color: white;
      display: flex;
      align-items: center;
      transition: background 80ms;
    }
    .item.selected { background: #88c0d0; color: #2e3440; font-weight: bold; }
  `;

  const MENU_HINTS = Hints.screen({
    directions: [Intent.UP, Intent.DOWN],
    actions: [Hints.action("A", "select"), Hints.action("B", "close")],
  });

  const STEPS = { [Intent.UP]: -1, [Intent.DOWN]: +1 };

  const showAddress = (node, url) => {
    const { protocol, host, href } = new URL(url);
    const origin = `${protocol}//${host}`;
    node.replaceChildren(
      element("span", "", protocol === "https:" ? "" : `${protocol}//`),
      element("span", "host", host),
      element("span", "", href.slice(origin.length)),
    );
  };

  KasualPad.BrowserMenu = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #feedback;
    #title = element("div", "title");
    #address = element("div", "address");
    #list = element("div", "items");
    #items = [];
    #selected = 0;

    #intentActions = {
      [Intent.UP]: () => this.#move(Intent.UP),
      [Intent.DOWN]: () => this.#move(Intent.DOWN),
      [Intent.SELECT]: () => this.#pick(),
      [Intent.CANCEL]: () => this.close(),
      [Intent.MENU]: () => this.close(),
    };

    constructor(feedback) {
      this.#feedback = feedback;
      this.#chrome.panel.append(this.#title, this.#address, this.#list);
    }

    get isOpen() {
      return this.#chrome.isShown;
    }

    hints() {
      return MENU_HINTS;
    }

    open(items) {
      this.#items = items;
      this.#selected = 0;
      this.#title.textContent = document.title;
      showAddress(this.#address, location.href);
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

    #move(direction) {
      const next = this.#selected + STEPS[direction];
      if (next < 0 || next >= this.#items.length) return;
      this.#selected = next;
      this.#feedback.play(Cue.CURSOR);
      this.#render();
    }

    #pick() {
      const { run } = this.#items[this.#selected];
      this.#feedback.play(Cue.SELECT);
      this.#chrome.hide();
      run();
    }

    #render() {
      this.#list.replaceChildren(...this.#items.map(({ label }, index) => {
        const node = element("div", "item", browser.i18n.getMessage(label));
        node.classList.toggle("selected", index === this.#selected);
        return node;
      }));
    }
  };
}
