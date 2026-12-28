{
  const { Cue, Hints, Intent } = KasualPad;

  const HANDLED = true;
  const WATCHING = "#/watch";
  const SEARCHING = "#/search";
  const SEARCH_LAUNCHER = 'ytlr-search-text-box, [idomkey="guide-item-0"] ytlr-button';
  const KEYS = {
    [Intent.UP]: { key: "ArrowUp", keyCode: 38 },
    [Intent.DOWN]: { key: "ArrowDown", keyCode: 40 },
    [Intent.LEFT]: { key: "ArrowLeft", keyCode: 37 },
    [Intent.RIGHT]: { key: "ArrowRight", keyCode: 39 },
    [Intent.SELECT]: { key: "Enter", keyCode: 13 },
    [Intent.CANCEL]: { key: "Escape", keyCode: 27 },
  };
  const CUES = { [Intent.SELECT]: Cue.SELECT, [Intent.CANCEL]: Cue.POPUP_CLOSE };

  const SELECT = Hints.action("A", "select");
  const BACK = Hints.action("B", "back");
  const navigating = (actions, autoHide = false) => Hints.screen({
    directions: Hints.ALL_WAYS,
    overlay: Hints.HOME_MENU,
    actions,
    autoHide,
  });
  const BROWSING_HINTS = navigating([SELECT, Hints.action("X", "search"), BACK]);
  const SEARCHING_HINTS = navigating([SELECT, BACK]);
  const WATCHING_HINTS = navigating([SELECT, BACK], true);

  const isAt = (place) => location.hash.startsWith(place);

  const press = (key) => {
    const target = document.activeElement ?? document.body;
    for (const type of ["keydown", "keyup"]) {
      target.dispatchEvent(new KeyboardEvent(type, { ...key, which: key.keyCode, bubbles: true, cancelable: true }));
    }
  };

  const clickOn = (element) => {
    for (const type of ["mousedown", "mouseup", "click"]) {
      element.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true }));
    }
  };

  KasualPad.YouTubeSite = class {
    #feedback = new KasualPad.SoundFeedback();

    isAnApp() {
      return true;
    }

    handle(intent) {
      const key = KEYS[intent];
      if (!key) return HANDLED;
      const cue = this.#cueFor(intent);
      press(key);
      if (cue) this.#feedback.play(cue);
      return HANDLED;
    }

    hints() {
      if (isAt(WATCHING)) return WATCHING_HINTS;
      return isAt(SEARCHING) ? SEARCHING_HINTS : BROWSING_HINTS;
    }

    async revealSearchInput() {
      const launcher = document.querySelector(SEARCH_LAUNCHER);
      if (launcher && !isAt(WATCHING) && !isAt(SEARCHING)) clickOn(launcher);
      return null;
    }

    #cueFor(intent) {
      if (KasualPad.isDirection(intent)) return isAt(WATCHING) ? null : Cue.CURSOR;
      return CUES[intent];
    }

    tick() {}

    focusScope() {
      return document;
    }

    navigableIn() {
      return [];
    }

    scrollsFreely() {
      return false;
    }

    isSearchLauncher() {
      return false;
    }

    commitText() {}

    ownsThePad() {
      return true;
    }

    yieldThePad() {}

    diagnostics() {
      return [`place: ${location.hash}`];
    }
  };

  KasualPad.navigateWithThePad(() => new KasualPad.YouTubeSite());
}
