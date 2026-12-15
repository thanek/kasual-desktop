{
  const { Intent } = KasualPad;

  const DIRECTION_KEYS = {
    ArrowUp: Intent.UP,
    ArrowDown: Intent.DOWN,
    ArrowLeft: Intent.LEFT,
    ArrowRight: Intent.RIGHT,
  };

  const BUTTON_KEYS = [
    { button: "A", key: "Enter", cap: "Enter", intent: Intent.SELECT },
    { button: "B", key: "Escape", cap: "Esc", intent: Intent.CANCEL },
    { button: "START", code: "Tab", cap: "Tab", intent: Intent.MENU },
    { button: "START", key: "ContextMenu", cap: "Menu", intent: Intent.MENU },
    { button: "Y", code: "Space", cap: "Space", intent: Intent.ACTIONS },
    { button: "X", code: "KeyQ", cap: "Q", intent: Intent.CLOSE },
    { button: "LB", code: "BracketLeft", cap: "[", intent: Intent.SECTION_PREV },
    { button: "RB", code: "BracketRight", cap: "]", intent: Intent.SECTION_NEXT },
    { button: "LT", code: "Minus", cap: "-", intent: Intent.VOLUME_DOWN },
    { button: "RT", code: "Equal", cap: "=", intent: Intent.VOLUME_UP },
  ];

  const hasModifier = (event) => event.ctrlKey || event.altKey || event.metaKey;

  const isTyping = () => KasualPad.isTextInput(document.activeElement);

  const shortcutOf = (event, offers) => BUTTON_KEYS.find(
    ({ code, button }) => code === event.code && !isTyping() && offers(button),
  );

  const intentOf = (event, offers) => {
    if (!event.isTrusted || hasModifier(event)) return undefined;
    const pressed = BUTTON_KEYS.find(({ key }) => key === event.key) ?? shortcutOf(event, offers);
    return DIRECTION_KEYS[event.key] ?? pressed?.intent;
  };

  const isDue = (event, intent) => !event.repeat || KasualPad.isRepeatable(intent);

  const consume = (event) => {
    event.preventDefault();
    event.stopImmediatePropagation();
  };

  KasualPad.keyCapOf = (button) => BUTTON_KEYS.find((keys) => keys.button === button)?.cap;

  KasualPad.KeySource = class {
    #onIntent;
    #onScreenKeyboard;
    #offers;
    #onKeysUsed;

    constructor({ onIntent, onScreenKeyboard, offers, onKeysUsed }) {
      this.#onIntent = onIntent;
      this.#onScreenKeyboard = onScreenKeyboard;
      this.#offers = offers;
      this.#onKeysUsed = onKeysUsed;
    }

    start() {
      addEventListener("keydown", this.#onKeyDown, true);
      addEventListener("keyup", this.#onKeyUp, true);
    }

    #onKeyDown = (event) => {
      if (this.#typedOnScreenKeyboard(event)) {
        consume(event);
        this.#onKeysUsed();
        return;
      }
      const intent = intentOf(event, this.#offers);
      if (intent === undefined) return;
      consume(event);
      this.#onKeysUsed();
      if (isDue(event, intent)) this.#onIntent(intent);
    };

    #onKeyUp = (event) => {
      if (intentOf(event, this.#offers) !== undefined) consume(event);
    };

    #typedOnScreenKeyboard(event) {
      return event.isTrusted
        && !hasModifier(event)
        && this.#onScreenKeyboard.isOpen
        && this.#onScreenKeyboard.typeFromKeyboard(event.key);
    }
  };
}
