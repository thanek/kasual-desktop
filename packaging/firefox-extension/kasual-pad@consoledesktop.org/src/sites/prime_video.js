{
  const { Intent, Hints } = KasualPad;

  const SEARCH_REVEAL_TIMEOUT_MS = 1500;
  const ROW_SCROLLS_WITHIN_MS = 1200;
  const HOME_PATH = "/storefront";
  const HOME_PATHS = /^(\/-\/\w+)?(\/region\/\w+)?\/?(storefront(\/home)?|offers\/nonprimehomepage)?\/?(ref=.*)?$/;

  const Selector = {
    ROW_SCROLL_LEFT: '[data-testid="left-arrow"]',
    ROW_SCROLL_RIGHT: '[data-testid="right-arrow"]',
    AT_THE_END: '[data-disabled="true"]',
    ROW_TILES: '[data-testid="card-container-list"]',
    OPEN_CARD: '[data-testid="card"] button[aria-expanded="true"]',
    HERO_PICTURE: '[data-testid="top-hero"] [data-testid="image-link"]',
    HOME_LINK: 'a[data-testid="pv-nav-home"]',
    SEARCH_LAUNCHER: '[data-testid="pv-nav-search-dropdown-trigger"]',
    SEARCH_INPUT: "input#pv-search-nav",
  };

  const ANY_ARROW = `${Selector.ROW_SCROLL_LEFT}, ${Selector.ROW_SCROLL_RIGHT}`;
  const REACHED_OTHERWISE = `${ANY_ARROW}, ${Selector.HERO_PICTURE}`;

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

  const rowAround = (focused) => {
    let ancestor = focused?.parentElement;
    while (ancestor && !ancestor.querySelector(ANY_ARROW)) ancestor = ancestor.parentElement;
    return ancestor ?? null;
  };

  const arrowOf = (row, selector) => {
    const arrows = row?.querySelectorAll(selector) ?? [];
    return arrows.length === 1 && !arrows[0].matches(Selector.AT_THE_END) ? arrows[0] : null;
  };

  const isOnHome = () => HOME_PATHS.test(location.pathname);

  const canGoBack = () => window.navigation?.canGoBack ?? history.length > 1;

  const goHome = () => location.assign(document.querySelector(Selector.HOME_LINK)?.href ?? HOME_PATH);

  KasualPad.PrimeVideoSite = class extends KasualPad.WebSite {
    #movingTiles = null;
    #movingUntil = -Infinity;

    isAnApp() {
      return true;
    }

    marksTheFocus() {
      return false;
    }

    actionFor(intent) {
      if (intent === Intent.SECTION_PREV) return (focus) => this.#scrollRow(focus.current, Selector.ROW_SCROLL_LEFT);
      if (intent === Intent.SECTION_NEXT) return (focus) => this.#scrollRow(focus.current, Selector.ROW_SCROLL_RIGHT);
      return super.actionFor(intent);
    }

    navigableIn(scope) {
      const widgets = super.navigableIn(scope).filter((element) => !element.matches(REACHED_OTHERWISE));
      const inTheMovingRow = widgets.filter((element) => this.#isInTheMovingRow(element));
      return inTheMovingRow.length > 0 ? inTheMovingRow : widgets;
    }

    openPopupTrigger() {
      return super.openPopupTrigger() ?? document.querySelector(Selector.OPEN_CARD);
    }

    browsingHints({ isPopupOpen }) {
      return isPopupOpen ? POPUP_HINTS : BROWSING_HINTS;
    }

    isSearchLauncher(element) {
      return element?.matches(Selector.SEARCH_LAUNCHER) === true;
    }

    async revealSearchInput() {
      if (!firstReachable(Selector.SEARCH_INPUT)) firstReachable(Selector.SEARCH_LAUNCHER)?.click();
      return KasualPad.waitFor(() => firstReachable(Selector.SEARCH_INPUT), SEARCH_REVEAL_TIMEOUT_MS);
    }

    closesOnAClick(trigger) {
      return !trigger.matches(Selector.OPEN_CARD) && super.closesOnAClick(trigger);
    }

    stepBack() {
      if (!isTheTopFrame) super.stepBack();
      else if (isOnHome()) return;
      else if (canGoBack()) history.back();
      else goHome();
    }

    #scrollRow(focused, selector) {
      const row = rowAround(focused);
      const arrow = arrowOf(row, selector);
      if (!arrow) return;
      this.#movingTiles = focused.closest(Selector.ROW_TILES);
      this.#movingUntil = performance.now() + ROW_SCROLLS_WITHIN_MS;
      arrow.click();
    }

    #isInTheMovingRow(element) {
      return performance.now() < this.#movingUntil && this.#movingTiles?.contains(element) === true;
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.PrimeVideoSite(addressToast));
}
