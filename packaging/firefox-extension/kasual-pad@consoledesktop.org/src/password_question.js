{
  KasualPad.PasswordQuestion = class {
    #dialog;

    constructor(feedback) {
      this.#dialog = new KasualPad.YesNoQuestion(feedback);
      browser.runtime.onMessage.addListener(({ askAboutThePassword }) => {
        if (!askAboutThePassword) return undefined;
        this.#open();
        return Promise.resolve(true);
      });
      browser.runtime.sendMessage({ anyPasswordQuestion: true })
        .then((reply) => reply?.askAboutThePassword && this.#open())
        .catch(() => {});
      addEventListener("pagehide", () => this.#leave());
    }

    get dialog() {
      return this.#dialog;
    }

    #open() {
      if (this.#dialog.isOpen) return;
      this.#dialog.ask({
        question: browser.i18n.getMessage("passwordQuestion"),
        suggested: true,
        onAnswer: (remember) => {
          browser.runtime.sendMessage({ passwordAnswer: remember ? "remember" : "notNow" }).catch(() => {});
        },
      });
    }

    #leave() {
      if (!this.#dialog.isOpen) return;
      this.#dialog.withdraw();
      browser.runtime.sendMessage({ passwordQuestionLeft: true }).catch(() => {});
    }
  };
}
