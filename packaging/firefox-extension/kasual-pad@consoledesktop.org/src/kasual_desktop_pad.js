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
  const REPLAYED_WITHIN_MS = 1000;
  const A_HOLD_IS_CONFIRMED_WITHIN_MS = 250;

  const released = () => ({ pressed: false, value: 0 });
  const PRESSED = Object.freeze({ pressed: true, value: 1 });

  const sameIntents = (some, others) => some.size === others.size && [...some].every((intent) => others.has(intent));

  KasualPad.KasualDesktopPad = class {
    #fed = false;
    #held = new Set();
    #analogs = new Map();
    #waitingFrames = [];
    #lastHeardAt = 0;

    constructor() {
      addEventListener("pagehide", () => this.#forget());
    }

    followKasualDesktop({ feedsThePad, holdsThePad }) {
      this.#fed = feedsThePad;
      if (holdsThePad) this.#forget();
    }

    follow({ pressed = [], released: letGo = [], analogs = {} }) {
      const arrivedAt = performance.now();
      this.#lastHeardAt = arrivedAt;
      this.#waitingFrames.push({ arrivedAt, pressed, letGo: [], analogs });
      if (letGo.length > 0) this.#waitingFrames.push({ arrivedAt, pressed: [], letGo, analogs: {} });
      this.#catchUpWithStaleFrames(arrivedAt);
    }

    confirmTheHold() {
      this.#lastHeardAt = performance.now();
    }

    readPads = () => {
      if (!this.#fed) return KasualPad.connectedGamepads();
      const now = performance.now();
      this.#catchUpWithStaleFrames(now);
      const isOutOfTouch = now - this.#lastHeardAt > A_HOLD_IS_CONFIRMED_WITHIN_MS;
      return [{ ...this.#replayUntilIntentsChange(), isOutOfTouch }];
    };

    #catchUpWithStaleFrames(now) {
      while (this.#waitingFrames.length > 0 && now - this.#waitingFrames[0].arrivedAt > REPLAYED_WITHIN_MS) {
        this.#apply(this.#waitingFrames.shift());
      }
    }

    #replayUntilIntentsChange() {
      let gamepad = this.#asGamepad();
      const before = KasualPad.activeIntents(gamepad);
      while (this.#waitingFrames.length > 0 && sameIntents(before, KasualPad.activeIntents(gamepad))) {
        this.#apply(this.#waitingFrames.shift());
        gamepad = this.#asGamepad();
      }
      return gamepad;
    }

    #apply({ pressed, letGo, analogs }) {
      for (const name of pressed) this.#held.add(name);
      for (const name of letGo) this.#held.delete(name);
      for (const [name, value] of Object.entries(analogs)) this.#analogs.set(name, value);
    }

    #forget() {
      this.#held.clear();
      this.#analogs.clear();
      this.#waitingFrames = [];
    }

    #asGamepad() {
      const buttons = Array.from({ length: BUTTON_COUNT }, released);
      for (const name of this.#held) {
        if (name in BUTTON_OF_PAD_FRAME) buttons[BUTTON_OF_PAD_FRAME[name]] = PRESSED;
      }
      for (const [name, index] of Object.entries(TRIGGER_BUTTON_OF)) {
        const pull = this.#analogs.get(name) ?? 0;
        if (pull > buttons[index].value) buttons[index] = { pressed: false, value: pull };
      }
      for (const direction of this.#dpadPressed()) buttons[direction] = PRESSED;
      const axes = Array.from({ length: AXIS_COUNT }, () => 0);
      for (const [name, index] of Object.entries(AXIS_OF_PAD_FRAME)) axes[index] = this.#analogs.get(name) ?? 0;
      return { id: "Kasual Desktop", mapping: "standard", connected: true, buttons, axes };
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
