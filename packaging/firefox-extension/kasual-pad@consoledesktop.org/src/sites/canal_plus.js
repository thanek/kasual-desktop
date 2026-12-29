{
  const { Intent } = KasualPad;

  const MENU = "#header";
  const MENU_BAR = `${MENU} [role="menubar"]:not([aria-hidden="true"])`;
  const BIG_PICTURE = 'section[class*="PromotionCarousel__section"]';
  const PICTURES = `${BIG_PICTURE} ul[role="presentation"]`;
  const PICTURE_SHOWN = `${PICTURES} a[href]`;
  const WIDE_TILES = '[class*="owsc-Carousel__list"]';
  const ROW_TILES = `:is([class*="ContentRowScroller__list"], ${WIDE_TILES})`;
  const ROW_ARROW = 'button[class*="contentRowButton"]';
  const OPEN_SEARCH = `${MENU} [role="search"]`;
  const FIRST_TILE = `#application-main-content :is(${ROW_TILES}, [class*="ContentGrid"]) a[href]`;
  const TABS = '[role="tablist"]';
  const TITLE_OVER_THE_PAGE_CLOSE = '[data-testid="immersive-close"]';
  const PLAYER_PANEL = "dialog#popup";
  const BACK_TO_THE_WHOLE_PANEL = '[data-testid$="-goBack"]';
  const PLAY = '[data-testid="primary-actions"] :is(a, button)';
  const SECTIONS_OF_A_TITLE = /\/h\/.*$/;

  const FOR_SCREEN_READERS = [
    "#application-content > a",
    "#application-content > button",
    'a[href^="#strate-"]',
  ].join(",");

  const OF_LITTLE_USE_ON_A_TV = [
    `${BIG_PICTURE} :is(a, button):not(${PICTURE_SHOWN})`,
    '[class*="ButtonList"] button',
    '[data-testid="shared-button"]',
    TITLE_OVER_THE_PAGE_CLOSE,
  ].join(",");

  const ON_TOP_OF_A_TILE = `a[href] button, ${ROW_TILES} a[href] ~ button`;

  const SELECTOR = {
    ROW_SCROLL_LEFT: `${ROW_ARROW}:first-child, button:has(~ ${WIDE_TILES})`,
    ROW_SCROLL_RIGHT: `${ROW_ARROW}:last-child, ${WIDE_TILES} ~ button`,
    AT_THE_END: ":disabled",
    ROW_TILES,
    TILE: `${ROW_TILES} > li`,
    REACHED_OTHERWISE: `${FOR_SCREEN_READERS}, ${OF_LITTLE_USE_ON_A_TV}`,
    SECTION: `${ROW_TILES}, ${BIG_PICTURE}, ${TABS}`,
    MENU,
    CURRENT_TAB: `${MENU_BAR} a[aria-current="page"]`,
    TOP_OF_A_PAGE: `${BIG_PICTURE}, header[class*="detailV5__header"]`,
    MAIN_BUTTON: `${PICTURE_SHOWN}, ${PLAY}`,
    HOME_LINK: `${MENU_BAR} a[href]`,
    SEARCH_LAUNCHER: "#application-header-search",
    SEARCH_INPUT: "input#headerSearch",
  };

  const firstReachable = (selector, scope = document) =>
    Array.from(scope.querySelectorAll(selector)).find(KasualPad.isReachable) ?? null;

  const STEP_TOWARDS = {
    [Intent.LEFT]: -1,
    [Intent.RIGHT]: +1,
  };

  const showThePictureNextTo = (shown, step) => {
    const pictures = Array.from(document.querySelectorAll(`${PICTURES} > li`));
    pictures[pictures.indexOf(shown.closest("li")) + step]?.querySelector("button")?.click();
  };

  KasualPad.CanalPlusSite = class extends KasualPad.StreamingSite {
    constructor(addressToast) {
      super(addressToast, SELECTOR);
    }

    currentPage() {
      return super.currentPage().replace(SECTIONS_OF_A_TITLE, "");
    }

    currentTab() {
      return super.currentTab() ?? document.querySelector(SELECTOR.HOME_LINK);
    }

    entry() {
      if (SECTIONS_OF_A_TITLE.test(location.pathname)) return firstReachable(PLAY);
      return super.entry() ?? firstReachable(FIRST_TILE);
    }

    primaryActionIn(scope) {
      return super.primaryActionIn(scope) ?? firstReachable(PLAY, scope);
    }

    landingFor(from, to) {
      const tabs = to.closest(TABS);
      const comesFromOutside = tabs !== from.closest(TABS);
      const selected = comesFromOutside ? tabs?.querySelector('[aria-selected="true"]') : null;
      return super.landingFor(from, selected ?? to);
    }

    isOutOfThePadsWay(widget) {
      return widget.matches(ON_TOP_OF_A_TILE);
    }

    tick(now, focus, state) {
      this.#letThePadReachThePictures();
      super.tick(now, focus, state);
    }

    handle(intent, focus) {
      const step = STEP_TOWARDS[intent];
      if (step && this.focusScope() === document && focus.current?.matches(PICTURE_SHOWN)) {
        this.scrollRow(focus.current, step);
        return true;
      }
      if (intent === Intent.CANCEL && (this.#stepsBackInThePlayerPanel() || this.#closesTheTitleOverThePage())) return true;
      return super.handle(intent, focus);
    }

    scrollRow(focused, step) {
      if (!focused?.matches(PICTURE_SHOWN)) {
        super.scrollRow(focused, step);
        return;
      }
      this.keepTheFocusWithinTheMoving(focused.closest(PICTURES));
      showThePictureNextTo(focused, step);
    }

    stepBack(focus) {
      const closeTheSearch = document.querySelector(`${OPEN_SEARCH} button`);
      if (closeTheSearch) closeTheSearch.click();
      else super.stepBack(focus);
    }

    #stepsBackInThePlayerPanel() {
      const panel = document.querySelector(PLAYER_PANEL);
      if (!panel) return false;
      const back = panel.querySelector(BACK_TO_THE_WHOLE_PANEL);
      if (back) back.click();
      else KasualPad.pressKey("Escape", panel);
      return true;
    }

    #closesTheTitleOverThePage() {
      const close = document.querySelector(TITLE_OVER_THE_PAGE_CLOSE);
      if (!close || !KasualPad.isInSight(close)) return false;
      this.expectAReturn();
      close.click();
      return true;
    }

    #letThePadReachThePictures() {
      document.querySelector(`${PICTURES}[aria-hidden]`)?.removeAttribute("aria-hidden");
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.CanalPlusSite(addressToast));
}
