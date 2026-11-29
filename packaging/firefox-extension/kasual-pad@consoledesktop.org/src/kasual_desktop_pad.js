{
  const STANDARD_BUTTON_OF = {
    SOUTH: 0,
    EAST: 1,
    NORTH: 2,
    WEST: 3,
    TL: 4,
    TR: 5,
    TL2: 6,
    TR2: 7,
    SELECT: 8,
    START: 9,
  };
  const TRIGGER_BUTTON_OF = { left_trigger: 6, right_trigger: 7 };
  const DPAD_BUTTONS = { up: 12, down: 13, left: 14, right: 15 };
  const STANDARD_AXIS_OF = { left_x: 0, left_y: 1, right_x: 2, right_y: 3 };
  const STANDARD_BUTTON_COUNT = 17;
  const STANDARD_AXIS_COUNT = 4;
  const DPAD_PRESSED_BEYOND = 0.5;

  const released = () => ({ pressed: false, value: 0 });
  const PRESSED = Object.freeze({ pressed: true, value: 1 });

  KasualPad.KasualDesktopPad = class {
    #held = new Set();
    #pressedSinceLastLook = new Set();
    #analogs = new Map();

    follow({ pressed = [], released: letGo = [], analogs = {} }) {
      for (const name of pressed) {
        this.#held.add(name);
        this.#pressedSinceLastLook.add(name);
      }
      for (const name of letGo) this.#held.delete(name);
      for (const [name, value] of Object.entries(analogs)) this.#analogs.set(name, value);
    }

    forget() {
      this.#held.clear();
      this.#pressedSinceLastLook.clear();
      this.#analogs.clear();
    }

    asGamepad() {
      const buttons = Array.from({ length: STANDARD_BUTTON_COUNT }, released);
      for (const name of new Set([...this.#held, ...this.#pressedSinceLastLook])) {
        if (name in STANDARD_BUTTON_OF) buttons[STANDARD_BUTTON_OF[name]] = PRESSED;
      }
      this.#pressedSinceLastLook.clear();
      for (const [name, index] of Object.entries(TRIGGER_BUTTON_OF)) {
        const pull = this.#analogs.get(name) ?? 0;
        if (pull > buttons[index].value) buttons[index] = { pressed: false, value: pull };
      }
      this.#pressDpad(buttons);
      const axes = Array.from({ length: STANDARD_AXIS_COUNT }, () => 0);
      for (const [name, index] of Object.entries(STANDARD_AXIS_OF)) axes[index] = this.#analogs.get(name) ?? 0;
      return { id: "Kasual Desktop", mapping: "standard", connected: true, buttons, axes };
    }

    #pressDpad(buttons) {
      const x = this.#analogs.get("dpad_x") ?? 0;
      const y = this.#analogs.get("dpad_y") ?? 0;
      if (y <= -DPAD_PRESSED_BEYOND) buttons[DPAD_BUTTONS.up] = PRESSED;
      if (y >= DPAD_PRESSED_BEYOND) buttons[DPAD_BUTTONS.down] = PRESSED;
      if (x <= -DPAD_PRESSED_BEYOND) buttons[DPAD_BUTTONS.left] = PRESSED;
      if (x >= DPAD_PRESSED_BEYOND) buttons[DPAD_BUTTONS.right] = PRESSED;
    }
  };
}
