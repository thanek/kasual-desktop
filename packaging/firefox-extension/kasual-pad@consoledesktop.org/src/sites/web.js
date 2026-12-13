{
  const { Intent, Hints, PageSections } = KasualPad;

  const OPEN_POPUP_TRIGGER = '[aria-haspopup][aria-expanded="true"]';
  const OPENS_ELSEWHERE = 'a[href][target]:not([target="_self"])';

  const BROWSING_HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    bumpers: Hints.pair(["LB", "RB"], "history"),
    triggers: Hints.pair(["LT", "RT"], "section"),
    overlay: Hints.HOME_MENU,
    actions: [Hints.action("A", "select"), Hints.action("X", "address"), Hints.action("B", "back")],
  });

  const DIALOG_HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    overlay: Hints.HOME_MENU,
    actions: [Hints.action("A", "select"), Hints.action("B", "close")],
  });

  const NOT_HANDLED = false;
  const HANDLED = true;

  const closePopupOpenedBy = (trigger, focus) => {
    KasualPad.pressKey("Escape");
    if (trigger.getAttribute("aria-expanded") === "true") trigger.click();
    focus.focusOn(trigger);
  };

  const closeDialog = (dialog) => {
    if (dialog instanceof HTMLDialogElement) dialog.close();
    else KasualPad.pressKey("Escape", dialog);
  };

  const handTheFocusToADialogFrame = () => {
    const modal = KasualPad.topmostModal();
    if (!modal || KasualPad.widgetsIn(modal).length > 0) return;
    modal.querySelector("iframe")?.focus();
  };

  const isBelowTheScreen = (element) => element.getBoundingClientRect().top >= innerHeight;

  const jumpToSection = (focus, step) => {
    const start = PageSections.startNextTo(focus.current, step);
    if (start === null) return;
    scrollTo({ top: start - innerHeight * PageSections.READING_LINE_RATIO, behavior: "instant" });
    const entry = PageSections.firstOf(KasualPad.widgetsIn(document), start);
    if (entry && !isBelowTheScreen(entry)) focus.jumpTo(entry);
  };

  KasualPad.WebSite = class {
    #addressBar = new KasualPad.AddressBar();
    #focusRing = new KasualPad.FocusRing();
    #frameHandover = new KasualPad.FrameHandover();

    #actions = {
      [Intent.CANCEL]: (focus) => this.#stepBack(focus),
      [Intent.SECTION_PREV]: () => history.back(),
      [Intent.SECTION_NEXT]: () => history.forward(),
      [Intent.VOLUME_DOWN]: (focus) => jumpToSection(focus, -1),
      [Intent.VOLUME_UP]: (focus) => jumpToSection(focus, +1),
    };

    handle(intent, focus) {
      const action = this.#actions[intent];
      action?.(focus);
      return action ? HANDLED : NOT_HANDLED;
    }

    tick(_now, focus) {
      handTheFocusToADialogFrame();
      this.#focusRing.follow(focus.current);
    }

    ownsThePad() {
      return this.#frameHandover.ownsThePad();
    }

    yieldThePad() {
      this.#focusRing.follow(null);
    }

    focusScope() {
      return KasualPad.topmostModal() ?? document;
    }

    diagnostics(focused) {
      return [
        `modal: ${KasualPad.describeElement(KasualPad.topmostModal())}`,
        `section: ${PageSections.describeSectionOf(focused)}`,
      ];
    }

    navigableIn(scope) {
      return KasualPad.widgetsIn(scope);
    }

    sameSection() {
      return true;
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
      return this.#addressBar.reveal();
    }

    hints() {
      return KasualPad.topmostModal() ? DIALOG_HINTS : BROWSING_HINTS;
    }

    mustNoticeBlurBeforeFocus() {
      return false;
    }

    commitText(input) {
      if (this.#addressBar.owns(input)) this.#addressBar.goWhereTyped();
      else input.form?.requestSubmit();
    }

    hasFreeFormLayout() {
      return true;
    }

    scrollsFreely() {
      return true;
    }

    activate(element) {
      if (element.matches(OPENS_ELSEWHERE)) location.assign(element.href);
      else element.click();
    }

    #stepBack(focus) {
      const openPopupTrigger = document.querySelector(OPEN_POPUP_TRIGGER);
      if (this.#addressBar.isShown) this.#addressBar.hide();
      else if (KasualPad.topmostModal()) closeDialog(KasualPad.topmostModal());
      else if (openPopupTrigger) closePopupOpenedBy(openPopupTrigger, focus);
      else history.back();
    }
  };

  KasualPad.navigateWithThePad(new KasualPad.WebSite());
}
