{
  const { Intent, Cue } = KasualPad;

  const PLAYER_PATH_PREFIX = "/watch/";
  const HOME_PATH = "/browse";
  const SEARCH_REVEAL_TIMEOUT_MS = 1500;
  const CONTROLS_HIDE_AFTER_IDLE_MS = 5000;
  const LONG_SEEK_STEPS = 3;
  const POINTER_NUDGE_PX = 24;
  const CONTROLS_GIVE_UP_AFTER_MS = 2000;

  const Selector = {
    PLAYER: '[data-uia="player"], .watch-video',
    PLAY_PAUSE: '[data-uia^="control-play-pause"]',
    PLAYER_BACK: '[data-uia="control-nav-back"]',
    SKIP_OR_NEXT_EPISODE: '[data-uia^="player-skip"], [data-uia^="next-episode-seamless-button"]',
    PICKER: '[data-uia="selector-audio-subtitle"], [data-uia="playback-speed"]',
    PICKED: '[data-uia^="audio-item-selected"], [data-uia="playback-speed-item-active"]',
    LIST_PICKER: '[data-uia="selector-episode"], [data-uia="selector-chapter"], [data-uia="selector-alt-cast"]',
    ACTIVE_LIST: '[role="listbox"]:not([aria-hidden="true"])',
    VOLUME: '[data-uia^="control-volume"]',
    MESSAGE: ".nf-modal-content",
    MESSAGE_CLOSE: ".nf-modal-content .nf-modal-dismiss-btn",
    RATING: '[data-uia="thumbs-selection-popover"]:not([aria-hidden="true"])',
    RATED: '[data-uia$="-rated-button"]',
    DETAILS_PLAY: '[data-uia*="play-button"]',
    SEARCH_LAUNCHER: '[data-uia*="search-box-launcher"], button[aria-label="Szukaj"], button[aria-label="Search"]',
    SEARCH_INPUT: '[data-uia*="search-box-input"], input#searchInput, input[type="search"]',
    HOME_LINK: `a[href="${HOME_PATH}"]`,
    PAGE_HEADER: 'header, [role="banner"], nav',
    OPENS_POPUP: "[aria-haspopup], [aria-expanded]",
    OPEN_POPUP_TRIGGER: '[aria-haspopup][aria-expanded="true"]',
    ROW_SCROLL_LEFT: '[data-uia^="carousel"][data-uia$="left-button"]',
    ROW_SCROLL_RIGHT: '[data-uia^="carousel"][data-uia$="right-button"]',
  };

  const { Hints, NetflixFloors } = KasualPad;

  const SCROLL_ROW = Hints.pair(["LB", "RB"], "scrollRow");
  const JUMP_FLOOR = Hints.pair(["LT", "RT"], "section");
  const SELECT = Hints.action("A", "select");
  const SKIP = Hints.action("Y", "skip");

  const BROWSING_HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    bumpers: SCROLL_ROW,
    triggers: JUMP_FLOOR,
    overlay: Hints.HOME_MENU,
    actions: [SELECT, Hints.action("X", "search"), Hints.action("B", "back")],
  });

  const DETAILS_HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    overlay: Hints.HOME_MENU,
    actions: [SELECT, Hints.action("B", "close")],
  });

  const watchingHints = (actions) => Hints.screen({
    directions: [Intent.LEFT, Intent.RIGHT],
    navLabel: "seek",
    adjust: [Intent.UP, Intent.DOWN],
    adjustLabel: "controls",
    bumpers: Hints.pair(["LB", "RB"], "seekLong"),
    triggers: Hints.VOLUME,
    actions,
    autoHide: true,
  });

  const controlsHints = (actions) => Hints.screen({
    directions: Hints.ALL_WAYS,
    triggers: Hints.VOLUME,
    actions,
  });

  const PICKER_HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    actions: [SELECT, Hints.action("B", "close")],
  });

  const LIST_PICKER_HINTS = Hints.screen({
    directions: [Intent.UP, Intent.DOWN],
    actions: [SELECT, Hints.action("B", "close")],
  });

  const PLAY_PAUSE = Hints.action("A", "playPause");
  const EXIT_PLAYER = Hints.action("B", "exitPlayer");
  const HIDE_CONTROLS = Hints.action("B", "hideControls");

  const WATCHING_HINTS = watchingHints([PLAY_PAUSE, EXIT_PLAYER]);
  const WATCHING_WITH_SKIP_HINTS = watchingHints([PLAY_PAUSE, SKIP, EXIT_PLAYER]);
  const CONTROLS_HINTS = controlsHints([SELECT, HIDE_CONTROLS]);
  const CONTROLS_WITH_SKIP_HINTS = controlsHints([SELECT, SKIP, HIDE_CONTROLS]);

  const visibleSearchInput = () =>
    Array.from(document.querySelectorAll(Selector.SEARCH_INPUT)).find(KasualPad.isReachable) ?? null;

  const focusedOnPage = () => {
    const active = document.activeElement;
    return active && active !== document.body ? active : null;
  };

  const isDismissible = (element) =>
    KasualPad.isTextInput(element)
    || element?.closest(Selector.PAGE_HEADER) != null
    || element?.matches(Selector.OPENS_POPUP) === true;

  const dismiss = (element) => {
    KasualPad.pressKey("Escape");
    element.blur();
  };

  const closePopup = (trigger, focus) => {
    KasualPad.pressKey("Escape");
    document.activeElement?.blur();
    focus.pointAt(trigger);
  };

  const focusedTextInput = () => (KasualPad.isTextInput(document.activeElement) ? document.activeElement : null);

  const isOnHome = () => location.pathname === HOME_PATH;

  const goHome = () => {
    const homeLink = document.querySelector(Selector.HOME_LINK);
    if (homeLink) homeLink.click();
    else location.assign(HOME_PATH);
  };

  const controlsShown = () => document.querySelector(Selector.PLAY_PAUSE) !== null;

  const canSkip = () => document.querySelector(Selector.SKIP_OR_NEXT_EPISODE) !== null;

  const topmostOverlay = () =>
    document.querySelector(Selector.MESSAGE)
    ?? document.querySelector(Selector.RATING)
    ?? KasualPad.topmostModal();

  const opensFromLauncher = (element) =>
    element.closest(`${Selector.PICKER}, ${Selector.RATING}, ${Selector.MESSAGE}`) !== null;

  const closeTopmostOverlay = () => {
    const messageClose = document.querySelector(Selector.MESSAGE_CLOSE);
    if (messageClose) messageClose.click();
    else KasualPad.pressKey("Escape");
  };

  const openPicker = () => document.querySelector(Selector.PICKER);

  const openListPicker = () => document.querySelector(Selector.LIST_PICKER);

  const pressKeyInListPicker = (key) => {
    const picker = openListPicker();
    KasualPad.pressKey(key, picker.querySelector(Selector.ACTIVE_LIST) ?? picker.firstElementChild);
  };

  const clickIfPresent = (selector) => {
    document.querySelector(selector)?.click();
  };

  const pressKeyTimes = (key, times) => {
    for (let i = 0; i < times; i += 1) KasualPad.pressKey(key);
  };

  const nearestEnclosing = (element, selector) => {
    for (let ancestor = element?.parentElement; ancestor; ancestor = ancestor.parentElement) {
      const match = ancestor.querySelector(selector);
      if (match) return match;
    }
    return null;
  };

  const scrollRow = (focused, buttonSelector) => {
    nearestEnclosing(focused, buttonSelector)?.click();
  };

  const jumpFloor = (focus, step) => {
    if (topmostOverlay()) return;
    const entry = NetflixFloors.entryNextTo(focus.current, step);
    if (!entry) return;
    if (NetflixFloors.isOnNavigationBar(entry)) scrollTo({ top: 0, behavior: "instant" });
    focus.jumpTo(entry);
  };

  KasualPad.NetflixSite = class {
    #controlsOpen = false;
    #launcher = null;
    #feedback = new KasualPad.SoundFeedback();
    #controlsWokenAt = 0;
    #controlsLastSeenAt = 0;
    #pointerNudge = POINTER_NUDGE_PX;
    #searchInput = null;

    #watchingActions = {
      [Intent.SELECT]: () => KasualPad.pressKey(" "),
      [Intent.LEFT]: () => KasualPad.pressKey("ArrowLeft"),
      [Intent.RIGHT]: () => KasualPad.pressKey("ArrowRight"),
      [Intent.SECTION_PREV]: () => pressKeyTimes("ArrowLeft", LONG_SEEK_STEPS),
      [Intent.SECTION_NEXT]: () => pressKeyTimes("ArrowRight", LONG_SEEK_STEPS),
      [Intent.VOLUME_DOWN]: () => KasualPad.pressKey("ArrowDown"),
      [Intent.VOLUME_UP]: () => KasualPad.pressKey("ArrowUp"),
      [Intent.ACTIONS]: () => clickIfPresent(Selector.SKIP_OR_NEXT_EPISODE),
      [Intent.UP]: () => this.#openControls(),
      [Intent.DOWN]: () => this.#openControls(),
      [Intent.CANCEL]: () => this.#leavePlayer(),
    };

    #controlsActions = {
      [Intent.VOLUME_DOWN]: () => KasualPad.pressKey("ArrowDown"),
      [Intent.VOLUME_UP]: () => KasualPad.pressKey("ArrowUp"),
      [Intent.ACTIONS]: () => clickIfPresent(Selector.SKIP_OR_NEXT_EPISODE),
      [Intent.CANCEL]: () => this.#closeControls(),
    };

    #pickerActions = {
      [Intent.CANCEL]: () => KasualPad.pressKey("Escape"),
    };

    #listPickerActions = {
      [Intent.UP]: () => this.#steerListPicker("ArrowUp", Cue.CURSOR),
      [Intent.DOWN]: () => this.#steerListPicker("ArrowDown", Cue.CURSOR),
      [Intent.SELECT]: () => this.#steerListPicker("Enter", Cue.SELECT),
      [Intent.CANCEL]: () => this.#steerListPicker("Escape", Cue.POPUP_CLOSE),
    };

    #browsingActions = {
      [Intent.CANCEL]: (focus) => this.#stepBack(focus),
      [Intent.SECTION_PREV]: (focus) => scrollRow(focus.current, Selector.ROW_SCROLL_LEFT),
      [Intent.SECTION_NEXT]: (focus) => scrollRow(focus.current, Selector.ROW_SCROLL_RIGHT),
      [Intent.VOLUME_DOWN]: (focus) => jumpFloor(focus, -1),
      [Intent.VOLUME_UP]: (focus) => jumpFloor(focus, +1),
    };

    isAnApp() {
      return true;
    }

    handle(intent, focus) {
      const action = this.#actionsForContext()[intent];
      if (this.#isPlayerOpen() && this.#controlsOpen) this.#wakeControls();
      action?.(focus);
      return action !== undefined || this.#isWatching();
    }

    tick(now) {
      if (controlsShown()) this.#controlsLastSeenAt = now;
      const controlsLost = now - this.#controlsLastSeenAt >= CONTROLS_GIVE_UP_AFTER_MS;
      const controlsIdle = now - this.#controlsWokenAt >= CONTROLS_HIDE_AFTER_IDLE_MS;
      if (!this.#isPlayerOpen() || controlsLost) this.#controlsOpen = false;
      else if (this.#controlsOpen && controlsIdle && !openPicker() && !openListPicker()) this.#closeControls();
    }

    focusScope() {
      if (!this.#isPlayerOpen()) return topmostOverlay() ?? document;
      if (!this.#controlsOpen || !controlsShown() || openListPicker()) return null;
      return openPicker() ?? document.querySelector(Selector.PLAYER);
    }

    diagnostics(focused) {
      if (this.#isPlayerOpen()) return [this.#describeControls()];
      return [
        `search input: ${KasualPad.describeElement(this.#searchInput)}`,
        `modal: ${KasualPad.describeElement(topmostOverlay())}`,
        `floor: ${NetflixFloors.describeFloorOf(focused)}`,
      ];
    }

    navigableIn(scope) {
      return NetflixFloors.navigableIn(scope);
    }

    sameSection(a, b) {
      return this.#isPlayerOpen() || NetflixFloors.sameFloor(a, b);
    }

    landingFor(from, to) {
      return this.#isPlayerOpen() ? to : NetflixFloors.landingFor(from, to);
    }

    activate(element) {
      if (!opensFromLauncher(element)) this.#launcher = element;
      if (element.matches(Selector.VOLUME)) KasualPad.pressKey("m");
      else element.click();
    }

    primaryActionIn(scope) {
      if (this.#returnsToLauncherIn(scope)) return this.#launcher;
      return Array.from(scope.querySelectorAll(this.#primaryActionSelectorIn(scope))).find(KasualPad.isReachable) ?? null;
    }

    letGoOf(element) {
      if (element === this.#searchInput && element.value === "") dismiss(element);
    }

    isSearchLauncher(element) {
      return element?.matches(Selector.SEARCH_LAUNCHER) === true;
    }

    async revealSearchInput() {
      if (this.#isPlayerOpen() || topmostOverlay()) return null;
      if (this.#searchInputStillOpen()) return this.#searchInput;
      if (!visibleSearchInput()) document.querySelector(Selector.SEARCH_LAUNCHER)?.click();
      this.#searchInput = await KasualPad.waitFor(
        () => visibleSearchInput() ?? focusedTextInput(), SEARCH_REVEAL_TIMEOUT_MS);
      return this.#searchInput;
    }

    hints() {
      if (!this.#isPlayerOpen()) return topmostOverlay() ? DETAILS_HINTS : BROWSING_HINTS;
      if (this.#controlsOpen && openListPicker()) return LIST_PICKER_HINTS;
      if (this.#controlsOpen && openPicker()) return PICKER_HINTS;
      if (this.#controlsOpen) return canSkip() ? CONTROLS_WITH_SKIP_HINTS : CONTROLS_HINTS;
      return canSkip() ? WATCHING_WITH_SKIP_HINTS : WATCHING_HINTS;
    }

    mustNoticeBlurBeforeFocus() {
      return this.#isPlayerOpen();
    }

    commitText() {}

    ownsThePad() {
      return true;
    }

    yieldThePad() {}

    hasFreeFormLayout() {
      return false;
    }

    scrollsFreely() {
      return !this.#isPlayerOpen();
    }

    #searchInputStillOpen() {
      return this.#searchInput?.isConnected === true && KasualPad.isReachable(this.#searchInput);
    }

    #isPlayerOpen() {
      return location.pathname.startsWith(PLAYER_PATH_PREFIX);
    }

    #isWatching() {
      return this.#isPlayerOpen() && !this.#controlsOpen;
    }

    #returnsToLauncherIn(scope) {
      return this.#launcher !== null
        && scope.contains(this.#launcher)
        && KasualPad.isReachable(this.#launcher);
    }

    #primaryActionSelectorIn(scope) {
      if (scope.matches(Selector.RATING)) return Selector.RATED;
      if (!this.#isPlayerOpen()) return Selector.DETAILS_PLAY;
      return openPicker() ? Selector.PICKED : Selector.PLAY_PAUSE;
    }

    #actionsForContext() {
      if (!this.#isPlayerOpen()) return this.#browsingActions;
      if (!this.#controlsOpen) return this.#watchingActions;
      if (openListPicker()) return this.#listPickerActions;
      return openPicker() ? this.#pickerActions : this.#controlsActions;
    }

    #openControls() {
      this.#controlsOpen = true;
      this.#launcher = null;
      this.#controlsLastSeenAt = performance.now();
      this.#wakeControls();
    }

    #closeControls() {
      this.#controlsOpen = false;
      const player = document.querySelector(Selector.PLAYER);
      if (player) KasualPad.movePointerOut(player);
    }

    #steerListPicker(key, cue) {
      pressKeyInListPicker(key);
      this.#feedback.play(cue);
    }

    #wakeControls(now = performance.now()) {
      const player = document.querySelector(Selector.PLAYER);
      this.#pointerNudge = -this.#pointerNudge;
      if (player) KasualPad.movePointerOver(player, this.#pointerNudge);
      this.#controlsWokenAt = now;
    }

    #describeControls() {
      const requested = this.#controlsOpen ? "requested" : "not requested";
      const shown = controlsShown() ? "shown" : "absent";
      const player = KasualPad.describeElement(document.querySelector(Selector.PLAYER));
      return `controls: ${requested}, play/pause ${shown}, player ${player}`;
    }

    #leavePlayer() {
      const backButton = document.querySelector(Selector.PLAYER_BACK);
      if (backButton) backButton.click();
      else history.back();
    }

    #stepBack(focus) {
      const openPopupTrigger = document.querySelector(Selector.OPEN_POPUP_TRIGGER);
      const focused = focusedOnPage();
      if (topmostOverlay()) closeTopmostOverlay();
      else if (openPopupTrigger) closePopup(openPopupTrigger, focus);
      else if (isDismissible(focused)) dismiss(focused);
      else if (!isOnHome()) goHome();
    }
  };
}

KasualPad.navigateWithThePad(() => new KasualPad.NetflixSite());
