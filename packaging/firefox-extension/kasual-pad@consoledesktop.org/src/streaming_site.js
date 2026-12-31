{
  const { Intent, Hints, firstReachable } = KasualPad;

  const SEARCH_REVEAL_TIMEOUT_MS = 1500;
  const MOVES_WITHIN_MS = 1200;
  const TABS = '[role="tablist"]';

  const browsingHints = (cancel) => Hints.screen({
    directions: Hints.ALL_WAYS,
    bumpers: Hints.pair(["LB", "RB"], "scrollRow"),
    triggers: Hints.pair(["LT", "RT"], "section"),
    overlay: Hints.HOME_MENU,
    actions: [Hints.action("A", "select"), Hints.action("X", "search"), Hints.action("B", cancel)],
  });

  const BROWSING_HINTS = browsingHints("back");
  const POPUP_HINTS = browsingHints("close");

  const NEIGHBOUR_TOWARDS = {
    [Intent.LEFT]: (tile) => tile.previousElementSibling,
    [Intent.RIGHT]: (tile) => tile.nextElementSibling,
  };

  const STEP_TOWARDS = {
    [Intent.LEFT]: -1,
    [Intent.RIGHT]: +1,
  };

  const isTheTopFrame = window === top;

  const enters = (area, from, to) => to.closest(area) !== null && from.closest(area) === null;

  const canGoBack = () => window.navigation?.canGoBack ?? history.length > 1;

  KasualPad.StreamingSite = class extends KasualPad.WebSite {
    #selector;
    #anyArrow;
    #reachedOtherwise;
    #section;
    #arrival = new KasualPad.Arrival(() => this.entry(), () => this.currentPage());
    #focused = null;
    #movingPart = null;
    #movingUntil = -Infinity;

    constructor(addressToast, selector) {
      super(addressToast);
      this.#selector = selector;
      this.#anyArrow = `${selector.ROW_SCROLL_LEFT}, ${selector.ROW_SCROLL_RIGHT}`;
      this.#reachedOtherwise = `${this.#anyArrow}, ${selector.REACHED_OTHERWISE}`;
      this.#section = `${selector.SECTION}, ${selector.MENU}`;
    }

    isAnApp() {
      return true;
    }

    marksTheFocus() {
      return false;
    }

    currentPage() {
      return location.pathname;
    }

    isOnHome() {
      return this.#homeLink()?.pathname === location.pathname;
    }

    mainButton() {
      const { TOP_OF_A_PAGE, MAIN_BUTTON } = this.#selector;
      return Array.from(document.querySelectorAll(TOP_OF_A_PAGE))
        .flatMap((top) => Array.from(top.querySelectorAll(MAIN_BUTTON)))
        .find((button) => KasualPad.isReachable(button) && !KasualPad.isFadedOut(button)) ?? null;
    }

    entry() {
      return this.mainButton();
    }

    currentTab() {
      return document.querySelector(this.#selector.CURRENT_TAB);
    }

    tick(now, focus, state) {
      super.tick(now, focus, state);
      if (!state.isBehindAQuestion && this.focusScope() === document) this.#arrival.follow(now, focus);
      this.#keepTheTopOfThePageWhole(focus);
    }

    sameSection(from, to) {
      const section = from.closest(this.#section);
      return section === null || section === to.closest(this.#section);
    }

    landingFor(from, to) {
      const { MENU, TOP_OF_A_PAGE } = this.#selector;
      const mainButton = this.mainButton();
      const isLeavingTheTop = from.closest(TOP_OF_A_PAGE) !== null;
      if (enters(MENU, from, to) && (isLeavingTheTop || !mainButton)) return this.currentTab() ?? to;
      const passesTheTop = enters(MENU, from, to) || enters(MENU, to, from) || enters(TOP_OF_A_PAGE, from, to);
      return (passesTheTop && mainButton) || to;
    }

    selectedTabOnEntering(from, to) {
      const tabs = to.closest(TABS);
      const comesFromOutside = tabs !== from.closest(TABS);
      return (comesFromOutside && tabs?.querySelector('[aria-selected="true"]')) || to;
    }

    handle(intent, focus) {
      this.#arrival.settle();
      if (this.#turnsThePicture(intent, focus)) return true;
      if (KasualPad.isDirection(intent)) this.#movingPart = null;
      return super.handle(intent, focus) || this.#bringsInTheNextTile(intent, focus);
    }

    actionFor(intent) {
      if (intent === Intent.SECTION_PREV) return (focus) => this.scrollRow(focus.current, -1);
      if (intent === Intent.SECTION_NEXT) return (focus) => this.scrollRow(focus.current, +1);
      return super.actionFor(intent);
    }

    scrollRow(focused, step) {
      const arrow = this.#arrowOfTheRowAround(focused, step);
      if (!arrow) return;
      this.keepTheFocusWithinTheMoving(focused.closest(this.#selector.ROW_TILES));
      arrow.click();
    }

    keepTheFocusWithinTheMoving(part) {
      this.#movingPart = part;
      this.#movingUntil = performance.now() + MOVES_WITHIN_MS;
    }

    navigableIn(scope) {
      const widgets = super.navigableIn(scope).filter((element) => !element.matches(this.#reachedOtherwise));
      return this.#isMoving ? widgets.filter((element) => this.#movingPart.contains(element)) : widgets;
    }

    browsingHints({ isPopupOpen }) {
      return isPopupOpen ? POPUP_HINTS : BROWSING_HINTS;
    }

    isSearchLauncher(element) {
      return element?.matches(this.#selector.SEARCH_LAUNCHER) === true;
    }

    async revealSearchInput() {
      const { SEARCH_INPUT, SEARCH_LAUNCHER } = this.#selector;
      if (!firstReachable(SEARCH_INPUT)) firstReachable(SEARCH_LAUNCHER)?.click();
      return KasualPad.waitFor(() => firstReachable(SEARCH_INPUT), SEARCH_REVEAL_TIMEOUT_MS);
    }

    expectAReturn() {
      this.#arrival.expectAReturn();
    }

    stepBack(focus) {
      this.expectAReturn();
      if (!isTheTopFrame) super.stepBack(focus);
      else if (this.isOnHome()) this.#returnToTheMenu(focus);
      else if (canGoBack()) history.back();
      else location.assign(this.#homeLink()?.href ?? "/");
    }

    #turnsThePicture(intent, focus) {
      const { PICTURE_SHOWN } = this.#selector;
      const step = STEP_TOWARDS[intent];
      const isOnAPicture = PICTURE_SHOWN !== undefined && focus.current?.matches(PICTURE_SHOWN) === true;
      if (!step || !isOnAPicture || this.focusScope() !== document) return false;
      this.scrollRow(focus.current, step);
      return true;
    }

    #bringsInTheNextTile(intent, focus) {
      const { TILE } = this.#selector;
      const tile = TILE ? focus.current?.closest(TILE) : null;
      const neighbour = tile && NEIGHBOUR_TOWARDS[intent]?.(tile);
      if (!neighbour || this.navigableIn(neighbour).length > 0) return false;
      neighbour.scrollIntoView({ inline: "nearest", block: "nearest", behavior: "instant" });
      const [entry] = this.navigableIn(neighbour);
      if (entry) focus.jumpTo(entry);
      return entry !== undefined;
    }

    #returnToTheMenu(focus) {
      const homeLink = this.#homeLink();
      if (!homeLink || homeLink === focus.current) return;
      focus.scrollToTop();
      focus.jumpTo(homeLink);
    }

    #keepTheTopOfThePageWhole(focus) {
      if (focus.current === this.#focused) return;
      this.#focused = focus.current;
      if (this.#focused?.closest(this.#selector.TOP_OF_A_PAGE)) focus.scrollToTop();
    }

    #homeLink() {
      return document.querySelector(this.#selector.HOME_LINK);
    }

    #rowAround(focused) {
      let ancestor = focused?.parentElement;
      while (ancestor && !ancestor.querySelector(this.#anyArrow)) ancestor = ancestor.parentElement;
      return ancestor ?? null;
    }

    #arrowOfTheRowAround(focused, step) {
      const { ROW_SCROLL_LEFT, ROW_SCROLL_RIGHT, AT_THE_END } = this.#selector;
      const arrows = this.#rowAround(focused)?.querySelectorAll(step < 0 ? ROW_SCROLL_LEFT : ROW_SCROLL_RIGHT) ?? [];
      return arrows.length === 1 && !arrows[0].matches(AT_THE_END) ? arrows[0] : null;
    }

    get #isMoving() {
      return this.#movingPart?.isConnected === true && performance.now() < this.#movingUntil;
    }
  };
}
