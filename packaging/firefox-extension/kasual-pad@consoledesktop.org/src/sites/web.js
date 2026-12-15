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
      Hints.action("START", "menu"),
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

  const closePopupOpenedBy = (trigger, focus) => {
    KasualPad.pressKey("Escape");
    if (trigger.getAttribute("aria-expanded") === "true") trigger.click();
    focus.focusOn(trigger);
  };

  const closeDialog = (dialog) => {
    if (dialog instanceof HTMLDialogElement) dialog.requestClose();
    else KasualPad.pressKey("Escape", dialog);
  };

  const handTheFocusToADialogFrame = (modal) => {
    if (!modal || KasualPad.widgetsIn(modal).length > 0) return;
    KasualPad.framesIn(modal).at(0)?.focus();
  };

  const isBelowTheScreen = (element) => element.getBoundingClientRect().top >= innerHeight;

  const jumpToSection = (focus, step) => {
    const start = PageSections.startNextTo(focus.current, step);
    if (start === null) return;
    scrollTo({ top: start - innerHeight * PageSections.READING_LINE_RATIO, behavior: "instant" });
    const entry = PageSections.firstOf(KasualPad.widgetsIn(document), start);
    if (entry && !isBelowTheScreen(entry)) focus.jumpTo(entry);
  };

  const isTheTopFrame = window === top;

  const ask = (question) => browser.runtime.sendMessage({ [question]: true });

  KasualPad.WebSite = class {
    #feedback = new KasualPad.SoundFeedback();
    #addressBar = new KasualPad.AddressBar();
    #menu = new KasualPad.BrowserMenu(this.#feedback);
    #addressToast = new KasualPad.AddressToast();
    #focusRing = new KasualPad.FocusRing();
    #frameHandover = new KasualPad.FrameHandover({ onGranted: () => this.#takeTheKeyboardIntoThisFrame() });
    #focused = null;
    #passwordQuestion = isTheTopFrame ? new KasualPad.PasswordQuestion(this.#feedback) : null;
    #permissionQuestion = isTheTopFrame ? new KasualPad.PermissionQuestion(this.#feedback) : null;
    #homePage = null;
    #modal = null;
    #modalCheckedAt = -Infinity;

    #actions = {
      [Intent.CANCEL]: (focus) => this.#cancel(focus),
      [Intent.SECTION_PREV]: () => history.back(),
      [Intent.SECTION_NEXT]: () => history.forward(),
      [Intent.VOLUME_DOWN]: (focus) => jumpToSection(focus, -1),
      [Intent.VOLUME_UP]: (focus) => jumpToSection(focus, +1),
      [Intent.ZOOM_IN]: () => this.#zoom(+1),
      [Intent.ZOOM_OUT]: () => this.#zoom(-1),
    };

    constructor() {
      new KasualPad.PasswordWatch();
      if (isTheTopFrame) this.#closeTheDialogWhenAFrameAsks();
      new KasualPad.KasualDesktopLink({
        onChange: ({ homePage }) => {
          this.#homePage = homePage ?? null;
        },
        onPadFrame: () => {},
      }).start();
    }

    handle(intent, focus, controller) {
      const question = this.#openQuestion;
      if (question) {
        question.handle(intent);
        return HANDLED;
      }
      if (this.#menu.isOpen) {
        this.#menu.handle(intent);
        return HANDLED;
      }
      if (intent === Intent.MENU) {
        this.#openMenu(controller);
        return HANDLED;
      }
      const action = this.#actions[intent];
      action?.(focus);
      return action ? HANDLED : NOT_HANDLED;
    }

    tick(now, focus) {
      this.#focused = focus.current;
      this.#followTheModal(now);
      this.#permissionQuestion?.keepUp({ isCovered: this.#isBusyWithSomethingElse() });
      this.#focusRing.follow(this.#openQuestion ? null : focus.current);
      if (isTheTopFrame) this.#addressToast.follow(this.#coversThePage());
    }

    ownsThePad() {
      return this.#frameHandover.ownsThePad({
        evenOverAFrame: this.#openQuestion !== undefined,
        focused: this.#focused,
      });
    }

    frameHoldingThePad() {
      return this.#frameHandover.frameHoldingThePad;
    }

    yieldThePad() {
      this.#focusRing.follow(null);
    }

    focusScope() {
      return this.#modal ?? document;
    }

    diagnostics(focused) {
      return [
        `modal: ${KasualPad.describeElement(this.#modal)}`,
        `section: ${PageSections.describeSectionOf(focused)}`,
      ];
    }

    navigableIn(scope) {
      const widgets = KasualPad.widgetsIn(scope);
      return scope === this.#modal ? [...widgets, ...KasualPad.framesIn(scope)] : widgets;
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

    async revealSearchInput(startingWith) {
      if (this.#menu.isOpen) this.#menu.close();
      return this.#addressBar.reveal(startingWith);
    }

    hints() {
      if (this.#openQuestion) return this.#openQuestion.hints();
      if (this.#menu.isOpen) return this.#menu.hints();
      if (this.#modal) return DIALOG_HINTS;
      return document.querySelector(OPEN_POPUP_TRIGGER) ? POPUP_HINTS : BROWSING_HINTS;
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

    #followTheModal(now) {
      const modalStillThere = this.#modal === null || this.#modal.isConnected;
      if (modalStillThere && now - this.#modalCheckedAt < MODAL_CHECK_INTERVAL_MS) return;
      this.#modalCheckedAt = now;
      const modal = KasualPad.topmostModalAcrossShadows();
      if (modal !== this.#modal && modal) this.#focusRing.raise();
      this.#modal = modal;
      if (!this.#openQuestion) handTheFocusToADialogFrame(modal);
    }

    get #openQuestion() {
      return [this.#passwordQuestion, this.#permissionQuestion]
        .map((question) => question?.dialog)
        .find((dialog) => dialog?.isOpen);
    }

    #isBusyWithSomethingElse() {
      return this.#menu.isOpen || this.#addressBar.isShown || this.#passwordQuestion.dialog.isOpen;
    }

    #coversThePage() {
      return this.#menu.isOpen || this.#addressBar.isShown || this.#openQuestion !== undefined;
    }

    async #openMenu(controller) {
      const openBookmarks = () => ask("openBookmarks");
      const homePage = this.#homePage;
      const onOwnPage = KasualPad.isAnExtensionPage;
      const address = onOwnPage ? "" : location.href;
      const isBookmarked = !onOwnPage && await ask("isThisTabBookmarked").catch(() => false);
      this.#menu.open({
        address,
        isBookmarked,
        actions: {
          back: () => history.back(),
          forward: () => history.forward(),
          reload: () => location.reload(),
          home: homePage ? () => location.assign(homePage) : openBookmarks,
          address: () => controller.openSearch(address),
          clear: address && (() => controller.openSearch()),
          star: !onOwnPage && (() => this.#flipBookmark(isBookmarked)),
          bookmarks: openBookmarks,
        },
      });
    }

    #zoom(step) {
      if (!isTheTopFrame) return;
      const percent = KasualPad.zoomThePage(step);
      if (percent === null) return;
      this.#feedback.play(Cue.CURSOR);
      this.#addressToast.say(browser.i18n.getMessage("zoomLevel", [String(percent)]));
    }

    #flipBookmark(isBookmarked) {
      if (isBookmarked) this.#changeBookmark("unbookmarkThisTab", "bookmarkRemoved");
      else this.#changeBookmark("bookmarkThisTab", "bookmarkAdded");
    }

    #changeBookmark(question, confirmation) {
      ask(question)
        .then(() => this.#addressToast.say(browser.i18n.getMessage(confirmation)))
        .catch((error) => console.warn(`Bookmark not changed: ${error.message}`));
    }

    #cancel(focus) {
      const openPopupTrigger = document.querySelector(OPEN_POPUP_TRIGGER);
      if (this.#addressBar.isShown) this.#addressBar.hide();
      else if (this.#modal) closeDialog(this.#modal);
      else if (openPopupTrigger) closePopupOpenedBy(openPopupTrigger, focus);
      else if (!isTheTopFrame) ask("cancelFromAFrame").catch(() => {});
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

  KasualPad.navigateWithThePad(() => new KasualPad.WebSite());
}
