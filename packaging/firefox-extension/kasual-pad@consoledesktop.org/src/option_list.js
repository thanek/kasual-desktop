{
  const { Intent, Cue, Hints, element } = KasualPad;

  const TOP = "15vh";
  const STYLE = `
    .panel { width: 720px; }
    .options { max-height: 560px; overflow: hidden; display: flex; flex-direction: column; gap: 8px; }
    .option {
      flex: none;
      padding: 14px 28px;
      border-radius: 16px;
      background: #434c5e;
      color: #eceff4;
      overflow-wrap: anywhere;
    }
    .option.picked::after { content: "✔"; float: right; }
    .option.chosen { background: #88c0d0; color: #2e3440; font-weight: bold; }
  `;

  const LIST_HINTS = Hints.screen({
    directions: [Intent.UP, Intent.DOWN],
    actions: [Hints.action("A", "select"), Hints.action("B", "close")],
  });

  const canBePicked = (option) => !option.disabled && !option.hidden && !option.parentElement.disabled;

  const pick = (select, option) => {
    if (option.selected) return;
    select.selectedIndex = option.index;
    select.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    select.dispatchEvent(new Event("change", { bubbles: true }));
  };

  KasualPad.OptionList = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #feedback;
    #list = element("div", "options");
    #select = null;
    #options = [];
    #chosen = 0;

    #intentActions = {
      [Intent.UP]: () => this.#move(-1),
      [Intent.DOWN]: () => this.#move(+1),
      [Intent.SELECT]: () => this.#pickTheChosen(),
      [Intent.CANCEL]: () => this.#close(Cue.POPUP_CLOSE),
    };

    static opensFor(target) {
      return target instanceof HTMLSelectElement && !target.multiple && target.size <= 1;
    }

    constructor(feedback) {
      this.#feedback = feedback;
      this.#chrome.panel.append(this.#list);
    }

    get isOpen() {
      return this.#chrome.isShown;
    }

    hints() {
      return LIST_HINTS;
    }

    handle(intent) {
      this.#intentActions[intent]?.();
    }

    open(select) {
      this.#options = Array.from(select.options).filter(canBePicked);
      if (this.#options.length === 0) return;
      this.#select = select;
      this.#list.replaceChildren(...this.#options.map((option) =>
        element("div", option.selected ? "option picked" : "option", option.label.trim())));
      this.#chrome.show();
      this.#chrome.takeTheKeyboard();
      this.#choose(Math.max(0, this.#options.findIndex((option) => option.selected)));
      this.#feedback.play(Cue.POPUP_OPEN);
    }

    #move(step) {
      const next = this.#chosen + step;
      if (!(next in this.#options)) return;
      this.#choose(next);
      this.#feedback.play(Cue.CURSOR);
    }

    #choose(index) {
      this.#chosen = index;
      Array.from(this.#list.children).forEach((row, at) => row.classList.toggle("chosen", at === index));
      this.#list.children[index].scrollIntoView({ block: "nearest" });
    }

    #pickTheChosen() {
      const option = this.#options[this.#chosen];
      this.#close(Cue.SELECT);
      if (option.isConnected) pick(this.#select, option);
    }

    #close(cue) {
      this.#chrome.hide();
      this.#feedback.play(cue);
    }
  };
}
