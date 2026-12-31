{
  const MENU = '[data-testid="explore-ui-nav-primary"]';
  const MENU_LINKS = `${MENU} #nav-list a[href]`;
  const BIG_PICTURE = '[data-testid="hero-carousel-shelf"]';
  const PICTURE_SHOWN = `${BIG_PICTURE} [aria-hidden="false"] a[href]`;
  const ROW_TILES = '[data-testid="set-shelf"]';
  const TILE_LINK = '[data-testid="set-item"]';
  const PLAY = '[data-testid="playback-action-button"]';
  const SEARCH_INPUT = "input#searchInput";
  const REMOVES_A_TILE = `${TILE_LINK} [role="button"]`;
  const WHO_IS_WATCHING = '[data-testid="select-profile"] main button';
  const OPENS_THE_ACCOUNT_MENU = "#active-profile";
  const ACCOUNT_MENU = "#nav-dropdown";
  const SHRINKS_THE_FILM = "toggle-mini-player";
  const PLAYER_SETTINGS = "dialog.settingsModal-dialog";
  const SETTINGS_IN_VIEW = '[role="menu"], [role="radiogroup"], [role="form"]';
  const BACK_TO_ALL_SETTINGS = ".modal-menu-header__back-button--container";
  const CLOSES_THE_SETTINGS = ".modal-menu-header__close-button--container";
  const LOCALE = /^\/[a-z]{2}-\w+(?=\/|$)/;
  const HOME_PLACES = ["", "/", "/home"];

  const SELECTOR = {
    ROW_SCROLL_LEFT: '[data-testid="arrow-left"]',
    ROW_SCROLL_RIGHT: '[data-testid="arrow-right"]',
    AT_THE_END: '[aria-disabled="true"]',
    ROW_TILES: `${ROW_TILES}, ${BIG_PICTURE}`,
    TILE: `${ROW_TILES} > *`,
    REACHED_OTHERWISE: `${MENU} button:not([data-testid]), [data-testid="hero-carousel-dots"] *`,
    SECTION: `${ROW_TILES}, ${BIG_PICTURE}, [role="tablist"]`,
    MENU,
    TOP_OF_A_PAGE: `[data-testid^="explore-sub-nav"], ${BIG_PICTURE}, [data-testid="details-featured-actions"]`,
    PICTURE_SHOWN,
    MAIN_BUTTON: `${PICTURE_SHOWN}, ${PLAY}`,
    HOME_LINK: `${MENU_LINKS}[href$="/home"]`,
    SEARCH_LAUNCHER: '[data-testid="navigation-item-search"]',
    SEARCH_INPUT,
  };

  const placeAt = (pathname) => pathname.replace(LOCALE, "");
  const isAFilm = ({ url }) => placeAt(new URL(url).pathname).startsWith("/play/");

  const pageTheFilmWasOpenedFrom = () =>
    navigation.entries().slice(0, navigation.currentEntry.index).findLast((entry) => !isAFilm(entry)) ?? null;

  KasualPad.DisneyPlusSite = class extends KasualPad.StreamingSite {
    constructor(addressToast) {
      super(addressToast, SELECTOR);
    }

    currentPage() {
      return placeAt(super.currentPage());
    }

    isOnHome() {
      return HOME_PLACES.includes(this.currentPage());
    }

    currentTab() {
      const tabs = Array.from(document.querySelectorAll(MENU_LINKS));
      return tabs.find((tab) => placeAt(tab.pathname) === this.currentPage())
        ?? document.querySelector(SELECTOR.HOME_LINK);
    }

    entry() {
      return KasualPad.firstReachable(SEARCH_INPUT)
        ?? KasualPad.firstReachable(WHO_IS_WATCHING)
        ?? super.entry()
        ?? KasualPad.firstReachable(`main ${TILE_LINK}`);
    }

    focusScope() {
      const scope = super.focusScope();
      return scope === document ? document.querySelector(ACCOUNT_MENU) ?? document : scope;
    }

    activate(element) {
      if (element.matches(OPENS_THE_ACCOUNT_MENU)) KasualPad.pressKey("Enter", element);
      else super.activate(element);
    }

    landingFor(from, to) {
      return super.landingFor(from, this.selectedTabOnEntering(from, to));
    }

    playerPanel() {
      const settings = KasualPad.firstRendered(PLAYER_SETTINGS);
      return settings && KasualPad.firstRendered(SETTINGS_IN_VIEW, settings);
    }

    closeThePlayerPanelOpenedBy() {
      const settings = KasualPad.firstRendered(PLAYER_SETTINGS);
      if (!settings) return;
      (KasualPad.firstRendered(BACK_TO_ALL_SETTINGS, settings)
        ?? KasualPad.firstRendered(CLOSES_THE_SETTINGS, settings))?.click();
    }

    leaveThePlayer() {
      this.expectAReturn();
      const page = pageTheFilmWasOpenedFrom();
      if (page) navigation.traverseTo(page.key);
      return page !== null;
    }

    isOutOfThePadsWay(widget) {
      return widget.matches(REMOVES_A_TILE) || KasualPad.closestAcrossShadows(widget, SHRINKS_THE_FILM) !== null;
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.DisneyPlusSite(addressToast));
}
