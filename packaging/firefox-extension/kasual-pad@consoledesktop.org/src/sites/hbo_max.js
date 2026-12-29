{
  const MENU = '[data-testid="navigationMenu"]';
  const HOME_LINK = `${MENU} a[href="/home"]`;
  const SIDE_MENU = '[data-testid="slideOutMenu"]';
  const BIG_PICTURE = '[data-testid="immersive-hero-container"]';
  const ROW_TILES = '[data-testid="tileList"]';
  const ARROW_SIDE = '[class*="StyledPaginationArrowLayoutContainer"]';
  const LANDING_PATH = "/";

  const OF_LITTLE_USE_ON_A_TV = [
    "#skipNavLink",
    "#browseAudioDescription",
    '[data-testid="dropdownToggleButton"]',
  ].join(",");

  const SELECTOR = {
    ROW_SCROLL_LEFT: `${ARROW_SIDE}:not(:last-child) button`,
    ROW_SCROLL_RIGHT: `${ARROW_SIDE}:last-child button`,
    AT_THE_END: ":disabled",
    ROW_TILES,
    TILE: `${ROW_TILES} > * > *`,
    REACHED_OTHERWISE: `[data-testid="immersive-hero-surface-button"], ${OF_LITTLE_USE_ON_A_TV}`,
    SECTION: `${ROW_TILES}, ${BIG_PICTURE}, [role="tablist"]`,
    MENU,
    TOP_OF_A_PAGE: `${BIG_PICTURE}, [data-testid="details-hero-container"]`,
    MAIN_BUTTON: '[data-testid="play_button"]',
    HOME_LINK,
    CURRENT_TAB: `${MENU} a[aria-current="page"]`,
    SEARCH_LAUNCHER: '[data-testid="search_button"]',
    SEARCH_INPUT: 'input[data-testid="searchBar_field"]',
  };

  KasualPad.HboMaxSite = class extends KasualPad.StreamingSite {
    constructor(addressToast) {
      super(addressToast, SELECTOR);
    }

    isOnHome() {
      return super.isOnHome() || location.pathname === LANDING_PATH;
    }

    currentTab() {
      return super.currentTab() ?? document.querySelector(HOME_LINK);
    }

    focusScope() {
      const scope = super.focusScope();
      return scope === document ? document.querySelector(SIDE_MENU) ?? document : scope;
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.HboMaxSite(addressToast));
}
