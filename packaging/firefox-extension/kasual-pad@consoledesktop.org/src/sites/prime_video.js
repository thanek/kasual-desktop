{
  const LANDING_PATHS = /^(\/-\/\w+)?(\/region\/\w+)?\/?(storefront(\/home)?|offers\/nonprimehomepage)?\/?(ref=.*)?$/;
  const OPEN_CARD = '[data-testid="card"] button[aria-expanded="true"]';

  const SELECTOR = {
    ROW_SCROLL_LEFT: '[data-testid="left-arrow"]',
    ROW_SCROLL_RIGHT: '[data-testid="right-arrow"]',
    AT_THE_END: '[data-disabled="true"]',
    ROW_TILES: '[data-testid="card-container-list"]',
    REACHED_OTHERWISE: '[data-testid="top-hero"] [data-testid="image-link"]',
    HOME_LINK: 'a[data-testid="pv-nav-home"]',
    SEARCH_LAUNCHER: '[data-testid="pv-nav-search-dropdown-trigger"]',
    SEARCH_INPUT: "input#pv-search-nav",
  };

  KasualPad.PrimeVideoSite = class extends KasualPad.StreamingSite {
    constructor(addressToast) {
      super(addressToast, SELECTOR);
    }

    isOnHome() {
      return super.isOnHome() || LANDING_PATHS.test(location.pathname);
    }

    openPopupTrigger() {
      return super.openPopupTrigger() ?? document.querySelector(OPEN_CARD);
    }

    closesOnAClick(trigger) {
      return !trigger.matches(OPEN_CARD) && super.closesOnAClick(trigger);
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.PrimeVideoSite(addressToast));
}
