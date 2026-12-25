{
  const { Hints } = KasualPad;

  const HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    overlay: Hints.HOME_MENU,
    actions: [Hints.action("A", "select")],
  });

  const NOT_HANDLED = false;

  KasualPad.TestPageSite = class {
    isAnApp() {
      return true;
    }

    handle() {
      return NOT_HANDLED;
    }

    tick() {}

    focusScope() {
      return document;
    }

    diagnostics() {
      return [];
    }

    navigableIn(scope) {
      return KasualPad.interactiveElementsIn(scope);
    }

    sameSection() {
      return true;
    }

    cardAround() {
      return null;
    }

    landingFor(_from, to) {
      return to;
    }

    primaryActionIn() {
      return null;
    }

    letGoOf() {}

    isSearchLauncher() {
      return false;
    }

    async revealSearchInput() {
      return null;
    }

    hints() {
      return HINTS;
    }

    mustNoticeBlurBeforeFocus() {
      return false;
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
      return true;
    }

    activate(element) {
      element.click();
    }
  };

  const showThePageWhatKasualDesktopSends = () => {
    const probe = document.documentElement.dataset;
    let padFrames = 0;
    new KasualPad.KasualDesktopLink({
      onChange: ({ feedsThePad }) => {
        probe.kasualDesktopFeedsThePad = feedsThePad;
      },
      onPadFrame: () => {
        padFrames += 1;
        probe.kasualDesktopPadFrames = padFrames;
      },
    }).start();
  };

  showThePageWhatKasualDesktopSends();
  KasualPad.navigateWithThePad(() => new KasualPad.TestPageSite());
}
