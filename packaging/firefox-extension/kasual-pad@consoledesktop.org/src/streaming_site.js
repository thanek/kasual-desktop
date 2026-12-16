{
  const { Intent, Hints } = KasualPad;

  const SEARCH_REVEAL_TIMEOUT_MS = 1500;
  const MOVES_WITHIN_MS = 1200;

  const browsingHints = (cancel) => Hints.screen({
    directions: Hints.ALL_WAYS,
    bumpers: Hints.pair(["LB", "RB"], "scrollRow"),
    triggers: Hints.pair(["LT", "RT"], "section"),
    overlay: Hints.HOME_MENU,
    actions: [Hints.action("A", "select"), Hints.action("X", "search"), Hints.action("B", cancel)],
  });

  const BROWSING_HINTS = browsingHints("back");
  const POPUP_HINTS = browsingHints("close");

  const isTheTopFrame = window === top;

  const firstReachable = (selector) =>
    Array.from(document.querySelectorAll(selector)).find(KasualPad.isReachable) ?? null;

  const canGoBack = () => window.navigation?.canGoBack ?? history.length > 1;

  KasualPad.StreamingSite = class extends KasualPad.WebSite {
    #selector;
    #anyArrow;
    #reachedOtherwise;
    #movingPart = null;
    #movingUntil = -Infinity;

    constructor(addressToast, selector) {
      super(addressToast);
      this.#selector = selector;
      this.#anyArrow = `${selector.ROW_SCROLL_LEFT}, ${selector.ROW_SCROLL_RIGHT}`;
      this.#reachedOtherwise = `${this.#anyArrow}, ${selector.REACHED_OTHERWISE}`;
    }

    isAnApp() {
      return true;
    }

    marksTheFocus() {
      return false;
    }

    isOnHome() {
      return this.#homeLink()?.pathname === location.pathname;
    }

    handle(intent, focus) {
      if (KasualPad.isDirection(intent)) this.#movingPart = null;
      return super.handle(intent, focus);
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

    stepBack(focus) {
      if (!isTheTopFrame) super.stepBack(focus);
      else if (this.isOnHome()) this.#returnToTheMenu(focus);
      else if (canGoBack()) history.back();
      else location.assign(this.#homeLink()?.href ?? "/");
    }

    #returnToTheMenu(focus) {
      const homeLink = this.#homeLink();
      if (!homeLink || homeLink === focus.current) return;
      focus.scrollToTop();
      focus.jumpTo(homeLink);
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
