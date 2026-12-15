{
  const { element, ABOVE_EVERYTHING } = KasualPad;

  const DESIGNED_FOR_LAYOUT_WIDTH_PX = 1440;

  const BASE_STYLE = `
    :host {
      all: initial;
      position: fixed;
      left: 0;
      right: 0;
      display: flex;
      justify-content: center;
      pointer-events: none;
      z-index: ${ABOVE_EVERYTHING};
      font: 26px system-ui, sans-serif;
    }
    .panel {
      box-sizing: border-box;
      width: 960px;
      padding: 20px;
      border-radius: 24px;
      background: rgba(46, 52, 64, 0.95);
      box-shadow: 0 12px 48px rgba(0, 0, 0, 0.6);
      display: flex;
      flex-direction: column;
      gap: 12px;
      color: #d8dee9;
      outline: none;
    }
  `;

  KasualPad.BROWSER_BAR_WIDTH_PX = 1240;

  KasualPad.ChromePanel = class {
    #host = element("div", "");
    #panel = element("div", "panel");
    #keyboardTakenFrom = null;

    constructor(top, style) {
      this.#host.style.top = top;
      this.#host.attachShadow({ mode: "closed" }).append(element("style", "", BASE_STYLE + style), this.#panel);
    }

    get panel() {
      return this.#panel;
    }

    get isShown() {
      return this.#host.isConnected;
    }

    show() {
      this.#panel.style.zoom = Math.min(1, innerWidth / DESIGNED_FOR_LAYOUT_WIDTH_PX);
      KasualPad.keepInOverlayRoot(this.#host);
    }

    takeTheKeyboard() {
      this.#keyboardTakenFrom = document.activeElement;
      window.focus();
      this.#panel.tabIndex = -1;
      this.#panel.focus({ preventScroll: true });
    }

    hide() {
      this.#host.remove();
      if (this.#keyboardTakenFrom?.isConnected) this.#keyboardTakenFrom.focus({ preventScroll: true });
      this.#keyboardTakenFrom = null;
    }
  };
}
