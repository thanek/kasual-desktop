{
  const { STANDARD_BUTTON: Button, STANDARD_AXIS: Axis } = KasualPad;

  const BUTTON_OF_PAD_FRAME = {
    SOUTH: Button.SOUTH,
    EAST: Button.EAST,
    NORTH: Button.NORTH,
    WEST: Button.WEST,
    TL: Button.TL,
    TR: Button.TR,
    TL2: Button.TL2,
    TR2: Button.TR2,
    SELECT: Button.SELECT,
    START: Button.START,
    THUMBL: Button.THUMBL,
    THUMBR: Button.THUMBR,
  };
  const TRIGGER_BUTTON_OF = { left_trigger: Button.TL2, right_trigger: Button.TR2 };
  const AXIS_OF_PAD_FRAME = { left_x: Axis.LEFT_X, left_y: Axis.LEFT_Y, right_x: Axis.RIGHT_X, right_y: Axis.RIGHT_Y };
  const BUTTON_COUNT = Math.max(...Object.values(Button)) + 1;
  const AXIS_COUNT = Math.max(...Object.values(Axis)) + 1;
  const DPAD_PRESSED_BEYOND = 0.5;

  const released = () => ({ pressed: false, value: 0 });
  const PRESSED = Object.freeze({ pressed: true, value: 1 });

  KasualPad.KasualDesktopPad = class {
    #fed = false;
    #held = new Set();
    #pressedSinceLastLook = new Set();
    #analogs = new Map();
    #dpadSinceLastLook = new Set();

    constructor() {
      addEventListener("pagehide", () => this.#forget());
    }

    followKasualDesktop({ feedsThePad, holdsThePad }) {
      this.#fed = feedsThePad;
      if (holdsThePad) this.#forget();
    }

    follow({ pressed = [], released: letGo = [], analogs = {} }) {
      for (const name of pressed) {
        this.#held.add(name);
        this.#pressedSinceLastLook.add(name);
      }
      for (const name of letGo) this.#held.delete(name);
      for (const [name, value] of Object.entries(analogs)) this.#analogs.set(name, value);
      for (const direction of this.#dpadPressed()) this.#dpadSinceLastLook.add(direction);
    }

    readPads = () => (this.#fed ? [this.#asGamepad()] : KasualPad.connectedGamepads());

    #forget() {
      this.#held.clear();
      this.#pressedSinceLastLook.clear();
      this.#analogs.clear();
      this.#dpadSinceLastLook.clear();
    }

    #asGamepad() {
      const buttons = Array.from({ length: BUTTON_COUNT }, released);
      for (const name of new Set([...this.#held, ...this.#pressedSinceLastLook])) {
        if (name in BUTTON_OF_PAD_FRAME) buttons[BUTTON_OF_PAD_FRAME[name]] = PRESSED;
      }
      this.#pressedSinceLastLook.clear();
      for (const [name, index] of Object.entries(TRIGGER_BUTTON_OF)) {
        const pull = this.#analogs.get(name) ?? 0;
        if (pull > buttons[index].value) buttons[index] = { pressed: false, value: pull };
      }
      this.#pressDpad(buttons);
      const axes = Array.from({ length: AXIS_COUNT }, () => 0);
      for (const [name, index] of Object.entries(AXIS_OF_PAD_FRAME)) axes[index] = this.#analogs.get(name) ?? 0;
      return { id: "Kasual Desktop", mapping: "standard", connected: true, buttons, axes };
    }

    #pressDpad(buttons) {
      for (const direction of new Set([...this.#dpadPressed(), ...this.#dpadSinceLastLook])) {
        buttons[direction] = PRESSED;
      }
      this.#dpadSinceLastLook.clear();
    }

    #dpadPressed() {
      const x = this.#analogs.get("dpad_x") ?? 0;
      const y = this.#analogs.get("dpad_y") ?? 0;
      return [
        ...(y <= -DPAD_PRESSED_BEYOND ? [Button.DPAD_UP] : []),
        ...(y >= DPAD_PRESSED_BEYOND ? [Button.DPAD_DOWN] : []),
        ...(x <= -DPAD_PRESSED_BEYOND ? [Button.DPAD_LEFT] : []),
        ...(x >= DPAD_PRESSED_BEYOND ? [Button.DPAD_RIGHT] : []),
      ];
    }
  };
}
