{
  const { Intent, Cue, Hints, PageSections } = KasualPad;

  const OPEN_POPUP_TRIGGER = '[aria-haspopup][aria-expanded="true"]';
  const OPENS_ELSEWHERE = 'a[href][target]:not([target="_self"])';

  const browsingHints = (extraActions) => Hints.screen({
    directions: Hints.ALL_WAYS,
    bumpers: Hints.pair(["LB", "RB"], "history"),
    triggers: Hints.pair(["LT", "RT"], "section"),
    overlay: Hints.HOME_MENU,
    actions: [
      Hints.action("A", "select"),
      Hints.action("X", "address"),
      ...extraActions,
    ],
  });

  const BROWSING_HINTS = browsingHints([]);
  const POPUP_HINTS = browsingHints([Hints.action("B", "close")]);

  const DIALOG_HINTS = Hints.screen({
    directions: Hints.ALL_WAYS,
    overlay: Hints.HOME_MENU,
    actions: [Hints.action("A", "select"), Hints.action("B", "close")],
  });

  const MODAL_CHECK_INTERVAL_MS = 200;
  const NOT_HANDLED = false;
  const HANDLED = true;

  const closeDialog = (dialog) => {
    if (dialog instanceof HTMLDialogElement) dialog.requestClose();
    else KasualPad.pressKey("Escape", dialog);
  };

  const handTheFocusToADialogFrame = (modal) => {
    if (!modal || KasualPad.widgetsIn(modal).length > 0) return;
    KasualPad.framesIn(modal).at(0)?.focus();
  };

  const isBelowTheScreen = (element) => element.getBoundingClientRect().top >= innerHeight;

  const jumpToSection = (focus, step, widgets) => {
    const start = PageSections.startNextTo(focus.current, step);
    if (start === null) return;
    scrollTo({ top: start - innerHeight * PageSections.READING_LINE_RATIO, behavior: "instant" });
    const entry = PageSections.firstOf(widgets, start);
    if (entry && !isBelowTheScreen(entry)) focus.jumpTo(entry);
  };

  const isTheTopFrame = window === top;

  KasualPad.WebSite = class {
    #feedback = new KasualPad.SoundFeedback();
    #addressToast;
    #focusRing = new KasualPad.FocusRing();
    #frameHandover = new KasualPad.FrameHandover({ onGranted: () => this.#takeTheKeyboardIntoThisFrame() });
    #player = new KasualPad.VideoPlayer({
      uncoverTheControls: () => this.uncoverThePlayerControls(),
      closeThePanelOpenedBy: (button) => this.closeThePlayerPanelOpenedBy(button),
      findThePanel: () => this.playerPanel(),
      leave: () => this.leaveThePlayer(),
      isOutOfThePadsWay: (widget) => this.isOutOfThePadsWay(widget),
    });
    #focused = null;
    #modal = null;
    #modalCheckedAt = -Infinity;

    #actions = {
      [Intent.CANCEL]: (focus) => this.#cancel(focus),
      [Intent.SECTION_PREV]: () => history.back(),
      [Intent.SECTION_NEXT]: () => history.forward(),
      [Intent.VOLUME_DOWN]: (focus) => jumpToSection(focus, -1, this.#widgetsIn(document)),
      [Intent.VOLUME_UP]: (focus) => jumpToSection(focus, +1, this.#widgetsIn(document)),
      [Intent.ZOOM_IN]: () => this.#zoom(+1),
      [Intent.ZOOM_OUT]: () => this.#zoom(-1),
    };

    constructor(addressToast) {
      this.#addressToast = addressToast;
      if (isTheTopFrame) this.#closeTheDialogWhenAFrameAsks();
    }

    isAnApp() {
      return false;
    }

    marksTheFocus() {
      return true;
    }

    actionFor(intent) {
      return this.#actions[intent];
    }

    handle(intent, focus) {
      if (this.#player.isOpen) return this.#player.handle(intent);
      const action = this.actionFor(intent);
      action?.(focus);
      return action ? HANDLED : NOT_HANDLED;
    }

    tick(now, focus, { isBehindAQuestion }) {
      this.#focused = focus.current;
      this.#followTheModal(now, isBehindAQuestion);
      this.#player.follow(now, this.#modal);
      this.#focusRing.follow(this.marksTheFocus() && !isBehindAQuestion ? focus.current : null);
    }

    ownsThePad({ evenOverAFrame }) {
      return this.#frameHandover.ownsThePad({ evenOverAFrame, focused: this.#focused });
    }

    frameHoldingThePad() {
      return this.#frameHandover.frameHoldingThePad;
    }

    yieldThePad() {
      this.#focusRing.follow(null);
    }

    focusScope() {
      return this.#player.isOpen ? this.#player.focusScope() : this.#modal ?? document;
    }

    diagnostics(focused) {
      return [
        `player: ${this.#player.describe()}`,
        `modal: ${KasualPad.describeElement(this.#modal)}`,
        `section: ${PageSections.describeSectionOf(focused)}`,
      ];
    }

    navigableIn(scope) {
      if (this.#player.isOpen) return this.#player.navigableIn(scope);
      const widgets = this.#widgetsNotUnderAVideo(scope);
      return scope === this.#modal ? [...widgets, ...KasualPad.framesIn(scope)] : widgets;
    }

    isOutOfThePadsWay() {
      return false;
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

    primaryActionIn(scope) {
      return this.#player.isOpen ? this.#player.primaryActionIn(scope) : null;
    }

    letGoOf() {}

    uncoverThePlayerControls() {}

    closeThePlayerPanelOpenedBy(button) {
      button.click();
    }

    playerPanel() {
      return null;
    }

    leaveThePlayer() {
      return NOT_HANDLED;
    }

    isSearchLauncher() {
      return false;
    }

    hints() {
      if (this.#player.isOpen) return this.#player.hints();
      if (this.#modal) return DIALOG_HINTS;
      return this.browsingHints({ isPopupOpen: this.openPopupTrigger() !== null });
    }

    openPopupTrigger() {
      return document.querySelector(OPEN_POPUP_TRIGGER);
    }

    closesOnAClick(trigger) {
      return trigger.getAttribute("aria-expanded") === "true";
    }

    browsingHints({ isPopupOpen }) {
      return isPopupOpen ? POPUP_HINTS : BROWSING_HINTS;
    }

    mustNoticeBlurBeforeFocus() {
      return false;
    }

    commitText(input) {
      input.form?.requestSubmit();
    }

    hasFreeFormLayout() {
      return !this.#player.isOpen;
    }

    scrollsFreely() {
      return !this.#player.isOpen;
    }

    activate(element) {
      if (this.#player.isOpen) this.#player.noteActivated(element);
      if (element.matches(OPENS_ELSEWHERE)) location.assign(element.href);
      else element.click();
    }

    stepBack() {
      if (!isTheTopFrame) browser.runtime.sendMessage({ cancelFromAFrame: true }).catch(() => {});
    }

    #widgetsIn(scope) {
      return KasualPad.widgetsIn(scope, { isOutOfThePadsWay: (widget) => this.isOutOfThePadsWay(widget) });
    }

    #widgetsNotUnderAVideo(scope) {
      const widgets = this.#widgetsIn(scope);
      if (!this.#player.coversThePage) return widgets;
      return widgets.filter((widget) => KasualPad.isOffTheScreen(widget) || KasualPad.isInSight(widget));
    }

    #followTheModal(now, isBehindAQuestion) {
      const modalStillThere = this.#modal === null || this.#modal.isConnected;
      if (modalStillThere && now - this.#modalCheckedAt < MODAL_CHECK_INTERVAL_MS) return;
      this.#modalCheckedAt = now;
      const modal = KasualPad.topmostModalAcrossShadows();
      if (modal !== this.#modal && modal) this.#focusRing.raise();
      this.#modal = modal;
      if (!isBehindAQuestion) handTheFocusToADialogFrame(modal);
    }

    #zoom(step) {
      if (!isTheTopFrame) return;
      const percent = KasualPad.zoomThePage(step);
      if (percent === null) return;
      this.#feedback.play(Cue.CURSOR);
      this.#addressToast.say(browser.i18n.getMessage("zoomLevel", [String(percent)]));
    }

    #cancel(focus) {
      const openPopupTrigger = this.openPopupTrigger();
      if (this.#modal) closeDialog(this.#modal);
      else if (openPopupTrigger) this.#closePopupOpenedBy(openPopupTrigger, focus);
      else this.stepBack(focus);
    }

    #closePopupOpenedBy(trigger, focus) {
      KasualPad.pressKey("Escape");
      if (this.closesOnAClick(trigger)) trigger.click();
      focus.focusOn(trigger);
    }

    #closeTheDialogWhenAFrameAsks() {
      browser.runtime.onMessage.addListener(({ cancelFromAFrame }, sender) => {
        const relayedByTheExtension = sender.tab === undefined;
        if (cancelFromAFrame && relayedByTheExtension && this.#modal) closeDialog(this.#modal);
      });
    }

    #takeTheKeyboardIntoThisFrame() {
      const target = this.#focused ?? document.activeElement;
      window.focus();
      if (target && target !== document.body) target.focus({ preventScroll: true });
    }
  };
}
