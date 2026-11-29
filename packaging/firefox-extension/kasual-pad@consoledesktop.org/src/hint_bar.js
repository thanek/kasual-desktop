{
  const AUTO_HIDE_AFTER_MS = 4000;
  const SVG_NAMESPACE = "http://www.w3.org/2000/svg";
  const HOME_ICON_PATH = "M8 1 0 8h2v7h4.5v-4.5h3V15H14V8h2z";

  const SURFACE_HI = "#3b4252";

  const STYLE = `
    :host {
      all: initial;
      position: fixed;
      left: 0;
      right: 0;
      bottom: 32px;
      display: flex;
      justify-content: center;
      pointer-events: none;
      z-index: 2147483647;
      font: 14px system-ui, sans-serif;
    }
    .bar {
      box-sizing: border-box;
      min-width: 832px;
      height: 60px;
      padding: 0 20px;
      border-radius: 30px;
      background: rgba(46, 52, 64, 0.8);
      display: flex;
      align-items: center;
      gap: 20px;
      transition: opacity 300ms, transform 300ms;
    }
    .bar.dozing { opacity: 0; transform: translateY(16px); }
    .bar.away { visibility: hidden; }
    .actions { margin-left: auto; display: flex; gap: 22px; }
    .hint, .glyphs { display: flex; align-items: center; }
    .hint { gap: 8px; }
    .glyphs { gap: 4px; }
    .label { color: #d8dee9; white-space: nowrap; }
    .glyph {
      box-sizing: border-box;
      min-width: 26px;
      height: 26px;
      border-radius: 13px;
      display: grid;
      place-items: center;
      color: white;
      font-weight: bold;
    }
    .letter { font-size: 14px; }
    .shoulder { min-width: 38px; font-size: 12px; background: ${SURFACE_HI}; }
    .arrow { font-size: 18px; }
    .icon { background: ${SURFACE_HI}; }
  `;

  const FACE_BUTTONS = {
    xbox: {
      A: ["A", "#3a9b35", "white"],
      B: ["B", "#cc3a3a", "white"],
      X: ["X", "#2f6fd1", "white"],
      Y: ["Y", "#e0b00f", "black"],
    },
    playstation: {
      A: ["✕", SURFACE_HI, "#8fb4f0"],
      B: ["○", SURFACE_HI, "#f07a7a"],
      X: ["□", SURFACE_HI, "#f09ad0"],
      Y: ["△", SURFACE_HI, "#6fd3ae"],
    },
    nintendo: {
      A: ["B", SURFACE_HI, "white"],
      B: ["A", SURFACE_HI, "white"],
      X: ["Y", SURFACE_HI, "white"],
      Y: ["X", SURFACE_HI, "white"],
    },
  };
  const SHOULDER_BUTTONS = {
    xbox: { LB: "LB", RB: "RB", LT: "LT", RT: "RT" },
    playstation: { LB: "L1", RB: "R1", LT: "L2", RT: "R2" },
    nintendo: { LB: "L", RB: "R", LT: "ZL", RT: "ZR" },
  };
  const DEFAULT_FAMILY = "xbox";
  const ARROWS = { up: "↑", down: "↓", left: "←", right: "→" };

  const element = (tag, className, text = "") => {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = text;
    return node;
  };

  const homeIcon = () => {
    const svg = document.createElementNS(SVG_NAMESPACE, "svg");
    svg.setAttribute("viewBox", "0 0 16 16");
    svg.setAttribute("width", "15");
    svg.setAttribute("height", "15");
    const path = document.createElementNS(SVG_NAMESPACE, "path");
    path.setAttribute("d", HOME_ICON_PATH);
    path.setAttribute("fill", "white");
    svg.append(path);
    return svg;
  };

  const ICONS = { home: homeIcon };

  const glyph = (name, family) => {
    const face = FACE_BUTTONS[family][name];
    if (face) {
      const [text, background, color] = face;
      const disc = element("span", "glyph letter", text);
      [disc.style.background, disc.style.color] = [background, color];
      return disc;
    }
    const shoulder = SHOULDER_BUTTONS[family][name];
    if (shoulder) return element("span", "glyph shoulder", shoulder);
    if (name in ARROWS) return element("span", "glyph arrow", ARROWS[name]);
    const disc = element("span", "glyph icon");
    disc.append(ICONS[name]());
    return disc;
  };

  const translated = (key) => browser.i18n.getMessage(key) || key;

  const hint = (glyphNames, label, family) => {
    const glyphs = element("span", "glyphs");
    glyphs.append(...glyphNames.map((name) => glyph(name, family)));
    const row = element("span", "hint");
    row.append(glyphs, element("span", "label", translated(label)));
    return row;
  };

  KasualPad.HintBar = class {
    #host = element("div", "");
    #bar = element("div", "bar");
    #shown = null;
    #family = DEFAULT_FAMILY;
    #lastActivityAt = 0;

    constructor() {
      const shadow = this.#host.attachShadow({ mode: "closed" });
      const style = element("style", "", STYLE);
      shadow.append(style, this.#bar);
    }

    wake(now = performance.now()) {
      this.#lastActivityAt = now;
    }

    stepAside() {
      this.#bar.classList.add("away");
    }

    comeBack(now = performance.now()) {
      this.#bar.classList.remove("away");
      this.wake(now);
    }

    useFamily(family) {
      const known = family in FACE_BUTTONS ? family : DEFAULT_FAMILY;
      if (known === this.#family) return;
      this.#family = known;
      if (this.#shown) this.#draw(this.#shown);
    }

    show(hints, now) {
      if (hints !== this.#shown) this.#render(hints, now);
      const dozing = hints.autoHide && now - this.#lastActivityAt > AUTO_HIDE_AFTER_MS;
      this.#bar.classList.toggle("dozing", dozing);
      this.#host.style.zoom = 1 / KasualPad.pageZoom();
      KasualPad.keepInOverlayRoot(this.#host);
    }

    #render(hints, now) {
      this.#draw(hints);
      this.#shown = hints;
      this.wake(now);
    }

    #draw(hints) {
      const family = this.#family;
      const actions = element("span", "actions");
      actions.append(...hints.actions.map(({ button, label }) => hint([button], label, family)));
      this.#bar.replaceChildren(...hints.clusters.map(({ glyphs, label }) => hint(glyphs, label, family)), actions);
    }
  };
}
