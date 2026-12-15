{
  const { Intent, Hints } = KasualPad;

  const MENU = Hints.action("START", "menu");
  const NOT_HANDLED = false;
  const HANDLED = true;

  const isTheTopFrame = window === top;

  const withTheMenuIn = new WeakMap();

  const withTheMenu = (hints) => {
    if (!withTheMenuIn.has(hints)) {
      withTheMenuIn.set(hints, Hints.screen({ ...hints, actions: [...hints.actions, MENU] }));
    }
    return withTheMenuIn.get(hints);
  };

  const ask = (question) => browser.runtime.sendMessage({ [question]: true });

  KasualPad.KioskShell = class {
    #page;
    #feedback;
    #addressToast;
    #addressBar = new KasualPad.AddressBar();
    #menu;
    #passwordQuestion = null;
    #permissionQuestion = null;
    #isKiosk = false;
    #homePage = null;

    constructor({ page, feedback, addressToast }) {
      this.#page = page;
      this.#feedback = feedback;
      this.#addressToast = addressToast;
      this.#menu = new KasualPad.BrowserMenu(feedback);
    }

    get isAsking() {
      return this.#openQuestion !== undefined;
    }

    followKasualDesktop({ isKiosk = false, homePage = null }) {
      this.#homePage = homePage;
      if (isKiosk && !this.#isKiosk) this.#startAskingForFirefox();
      this.#isKiosk = isKiosk;
    }

    handle(intent, controller) {
      const inFront = this.#openQuestion ?? (this.#menu.isOpen ? this.#menu : null);
      if (inFront) inFront.handle(intent);
      else if (intent === Intent.MENU && this.#offersTheMenu) this.#openMenu(controller);
      else if (intent === Intent.CANCEL && this.#addressBar.isShown) this.#addressBar.hide();
      else return NOT_HANDLED;
      return HANDLED;
    }

    tick() {
      this.#permissionQuestion?.keepUp({ isCovered: this.#isBusyWithSomethingElse() });
      if (isTheTopFrame && this.#isKiosk && !this.#passesForAnApp) this.#addressToast.follow(this.#coversThePage());
    }

    hints() {
      if (this.isAsking) return this.#openQuestion.hints();
      if (this.#menu.isOpen) return this.#menu.hints();
      const hints = this.#page.hints();
      return this.#offersTheMenu ? withTheMenu(hints) : hints;
    }

    async revealSearchInput() {
      if (this.isAsking) return null;
      if (this.#menu.isOpen) this.#menu.close();
      return this.#page.isAnApp() ? this.#page.revealSearchInput() : this.#addressBar.reveal("");
    }

    commitText(input) {
      if (this.#addressBar.owns(input)) this.#addressBar.goWhereTyped();
      else this.#page.commitText(input);
    }

    get #passesForAnApp() {
      return this.#homePage !== null && this.#page.isAnApp();
    }

    get #offersTheMenu() {
      return this.#isKiosk && !this.#passesForAnApp;
    }

    get #openQuestion() {
      return [this.#passwordQuestion, this.#permissionQuestion]
        .map((question) => question?.dialog)
        .find((dialog) => dialog?.isOpen);
    }

    #startAskingForFirefox() {
      new KasualPad.PasswordWatch();
      if (!isTheTopFrame) return;
      this.#passwordQuestion = new KasualPad.PasswordQuestion(this.#feedback);
      this.#permissionQuestion = new KasualPad.PermissionQuestion(this.#feedback);
    }

    #isBusyWithSomethingElse() {
      return this.#menu.isOpen || this.#addressBar.isShown || this.#passwordQuestion.dialog.isOpen;
    }

    #coversThePage() {
      return this.#menu.isOpen || this.#addressBar.isShown || this.isAsking;
    }

    async #openMenu(controller) {
      const openBookmarks = () => ask("openBookmarks");
      const homePage = this.#homePage;
      const onOwnPage = KasualPad.isAnExtensionPage;
      const address = onOwnPage ? "" : location.href;
      const isBookmarked = !onOwnPage && await ask("isThisTabBookmarked").catch(() => false);
      const typeAnAddress = (startingWith) => controller.typeInto(this.#addressBar.reveal(startingWith));
      this.#menu.open({
        address,
        isBookmarked,
        actions: {
          back: () => history.back(),
          forward: () => history.forward(),
          reload: () => location.reload(),
          home: homePage ? () => location.assign(homePage) : openBookmarks,
          address: () => typeAnAddress(address),
          clear: address && (() => typeAnAddress("")),
          star: !onOwnPage && (() => this.#flipBookmark(isBookmarked)),
          bookmarks: openBookmarks,
        },
      });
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
  };
}
