{
  const { Intent, Cue } = KasualPad;

  KasualPad.PadController = class {
    #page;
    #shell;
    #focus;
    #keyboard;
    #feedback;

    constructor({ page, shell, focus, keyboard, feedback }) {
      this.#page = page;
      this.#shell = shell;
      this.#focus = focus;
      this.#keyboard = keyboard;
      this.#feedback = feedback;
    }

    handle(intent) {
      if (this.#keyboard.isOpen) this.#keyboard.handle(intent);
      else if (intent === Intent.CLOSE) this.openSearch();
      else if (!this.#shell.handle(intent, this)) this.#handleOnPage(intent);
    }

    hints() {
      return this.#keyboard.isOpen ? this.#keyboard.hints() : this.#shell.hints();
    }

    scrollBy(pixels) {
      if (!this.#keyboard.isOpen && this.#page.scrollsFreely()) this.#focus.scrollBy(pixels);
    }

    tick(now) {
      this.#page.tick(now, this.#focus, { isBehindAQuestion: this.#shell.isAsking });
      this.#focus.followScope();
    }

    async openSearch() {
      this.typeInto(await this.#shell.revealSearchInput());
    }

    typeInto(input) {
      if (!input || this.#keyboard.isOpen) return;
      this.#focus.focusOn(input);
      this.#keyboard.open(input);
    }

    #handleOnPage(intent) {
      const closesOverlay = intent === Intent.CANCEL && this.#focus.isInOverlay;
      const handledByPage = this.#page.handle(intent, this.#focus);
      if (closesOverlay) this.#leaveOverlay();
      if (handledByPage) return;
      if (intent === Intent.SELECT) this.#select();
      else if (KasualPad.isDirection(intent)) this.#focus.move(intent);
    }

    #leaveOverlay() {
      this.#feedback.play(Cue.POPUP_CLOSE);
      this.#focus.leaveOverlay();
    }

    #select() {
      const { current } = this.#focus;
      if (KasualPad.isTextInput(current)) this.#keyboard.open(current);
      else if (this.#page.isSearchLauncher(current)) this.openSearch();
      else this.#focus.activate();
    }
  };
}
