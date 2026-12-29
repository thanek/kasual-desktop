{
  const LOCALE = /^\/-\/\w+/;
  const LANDING_PATHS = /^(\/-\/\w+)?(\/region\/\w+)?\/?(storefront(\/home)?|offers\/nonprimehomepage)?\/?(ref=.*)?$/;
  const DETAILS_BEYOND_THE_PATH = /(\/ref=.*|\/)$/;
  const OPEN_CARD = '[data-testid="card"] button[aria-expanded="true"]';
  const ROW_TILES = '[data-testid="card-container-list"]';
  const BIG_PICTURE = '[data-testid="top-hero"]';
  const ONE_OF_THE_BIG_PICTURES = `${BIG_PICTURE} [data-testid="top-hero-card"]`;
  const MENU = '[data-testid="pv-navigation-bar"]';

  const OPENS_A_CARD_THAT_HAS_A_LINK = [
    '[data-testid="packshot"] > button:has(+ a[href])',
    '[data-testid="super-carousel-card"]:has([data-testid="poster-link"]) [data-testid="poster-focus-button"]',
  ].join(",");

  const OF_LITTLE_USE_ON_A_TV = [
    '[data-testid="channelLogo-link"]',
    '[data-testid="pv-nav-locale-selector-dropdown-trigger"]',
    '[data-testid="cast-texts"]',
    '[data-testid="metadata-row"] a',
  ].join(",");

  const SELECTOR = {
    ROW_SCROLL_LEFT: '[data-testid="left-arrow"]',
    ROW_SCROLL_RIGHT: '[data-testid="right-arrow"]',
    AT_THE_END: '[data-disabled="true"]',
    ROW_TILES,
    TILE: `${ROW_TILES} > *`,
    REACHED_OTHERWISE: [
      `${BIG_PICTURE} [data-testid="image-link"]`,
      `${BIG_PICTURE} [data-testid="draper-player-link"]`,
      OPENS_A_CARD_THAT_HAS_A_LINK,
      OF_LITTLE_USE_ON_A_TV,
    ].join(","),
    SECTION: `${ROW_TILES}, ${BIG_PICTURE}`,
    MENU,
    TOP_OF_A_PAGE: `${BIG_PICTURE}, [data-testid="atf-component-next-gen"]`,
    MAIN_BUTTON: '[data-testid="action-box"] .fbl-btn, #dv-action-box .fbl-btn',
    HOME_LINK: 'a[data-testid="pv-nav-home"]',
    SEARCH_LAUNCHER: '[data-testid="pv-nav-search-dropdown-trigger"]',
    SEARCH_INPUT: "input#pv-search-nav",
  };

  const placeInTheShop = (pathname) => pathname.replace(LOCALE, "").replace(DETAILS_BEYOND_THE_PATH, "");

  const isInAHiddenPicture = (widget) => {
    const picture = widget.closest(ONE_OF_THE_BIG_PICTURES);
    return picture !== null && KasualPad.isFadedOut(picture);
  };

  KasualPad.PrimeVideoSite = class extends KasualPad.StreamingSite {
    constructor(addressToast) {
      super(addressToast, SELECTOR);
    }

    isOnHome() {
      return super.isOnHome() || LANDING_PATHS.test(location.pathname);
    }

    currentTab() {
      const tabs = Array.from(document.querySelectorAll(`${MENU} a[href]`)).filter(KasualPad.isReachable);
      const here = placeInTheShop(location.pathname);
      return tabs.find((tab) => placeInTheShop(tab.pathname) === here)
        ?? tabs.find((tab) => tab.matches(SELECTOR.HOME_LINK))
        ?? null;
    }

    tick(now, focus, state) {
      super.tick(now, focus, state);
      this.#followTheBigPicture(focus);
    }

    navigableIn(scope) {
      return super.navigableIn(scope).filter((widget) => !isInAHiddenPicture(widget));
    }

    openPopupTrigger() {
      return super.openPopupTrigger() ?? document.querySelector(OPEN_CARD);
    }

    closesOnAClick(trigger) {
      return !trigger.matches(OPEN_CARD) && super.closesOnAClick(trigger);
    }

    #followTheBigPicture(focus) {
      if (!focus.current || !isInAHiddenPicture(focus.current)) return;
      const mainButton = this.mainButton();
      if (mainButton) focus.focusOn(mainButton);
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.PrimeVideoSite(addressToast));
}
