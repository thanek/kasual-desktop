{
  const BIG_PICTURE = '[data-testid="epic-stage"]';
  const PICTURE_DOT = '[data-testid^="pagination-dot-"]';
  const OVER_THE_PLAYER_CONTROLS = [
    '[data-testid="clips-playlist-scrim"]',
    '[data-testid="skip-overlay-scrim"]',
    '[data-testid="video-summary-overlay-scrim"]',
  ].join(",");
  const OPEN_MENU_SCRIM = "amp-contextual-menu-scrim";
  const CURRENT = '[aria-selected="true"]';
  const OF_LITTLE_USE_ON_A_TV = [
    '[data-testid="video-control-mute"]',
    '[data-testid="header-title"] a',
    ".button-wrapper__note button",
  ].join(",");

  const PLAYER = '[data-testid="playback-view"]';
  const MENU_BUTTON = ".contextual-menu__trigger";

  const SELECTOR = {
    ROW_SCROLL_LEFT: '[data-testid="shelf-button-left"]',
    ROW_SCROLL_RIGHT: '[data-testid="shelf-button-right"]',
    AT_THE_END: ":disabled",
    ROW_TILES: '[data-testid="shelf-item-list"]',
    REACHED_OTHERWISE: `${BIG_PICTURE} ${PICTURE_DOT}, [data-testid="superhero-media-scrim"], ${OF_LITTLE_USE_ON_A_TV}`,
    SECTION: '[data-testid="section-container"]',
    MENU: '[data-testid="header"]',
    CURRENT_TAB: '.navigation-tabs [aria-current="page"] a',
    TOP_OF_A_PAGE: `${BIG_PICTURE}, [data-testid="product-header"]`,
    MAIN_BUTTON: '[data-testid="capsule-button"]',
    HOME_LINK: ".navigation-tabs li:first-child a",
    SEARCH_LAUNCHER: '[data-testid="search-input"] button',
    SEARCH_INPUT: 'input[data-testid="search-input__text-field"]',
  };

  const turnThePicture = (bigPicture, step) => {
    const dots = Array.from(bigPicture.querySelectorAll(PICTURE_DOT));
    dots[dots.findIndex((dot) => dot.matches(CURRENT)) + step]?.click();
  };

  const opensTheMenuOfATile = (widget) => {
    const player = document.querySelector(PLAYER);
    return widget.matches(MENU_BUTTON) && !(player && KasualPad.containsAcrossShadows(player, widget));
  };

  KasualPad.AppleTvSite = class extends KasualPad.StreamingSite {
    constructor(addressToast) {
      super(addressToast, SELECTOR);
    }

    navigableIn(scope) {
      return super.navigableIn(scope).filter((widget) => !opensTheMenuOfATile(widget));
    }

    scrollRow(focused, step) {
      const bigPicture = focused?.closest(BIG_PICTURE);
      if (!bigPicture) {
        super.scrollRow(focused, step);
        return;
      }
      this.keepTheFocusWithinTheMoving(bigPicture);
      turnThePicture(bigPicture, step);
    }

    uncoverThePlayerControls() {
      document.querySelector(OVER_THE_PLAYER_CONTROLS)?.click();
    }

    closeThePlayerPanelOpenedBy(button) {
      const scrim = document.querySelector(OPEN_MENU_SCRIM)?.shadowRoot?.querySelector("button");
      if (scrim) scrim.click();
      else super.closeThePlayerPanelOpenedBy(button);
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.AppleTvSite(addressToast));
}
