{
  const { Intent, Cue, Hints, element } = KasualPad;

  const TOP = "35vh";
  const STYLE = `
    .question { color: white; font-weight: bold; text-align: center; }
  `;

  const QUESTION_HINTS = Hints.screen({
    actions: [Hints.action("A", "rememberPassword"), Hints.action("B", "notNow")],
  });

  KasualPad.PasswordQuestion = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #feedback;

    #intentActions = {
      [Intent.SELECT]: () => this.#answer("remember"),
      [Intent.CANCEL]: () => this.#answer("notNow"),
    };

    constructor(feedback) {
      this.#feedback = feedback;
      this.#chrome.panel.append(element("div", "question", browser.i18n.getMessage("passwordQuestion")));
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

    get isOpen() {
      return this.#chrome.isShown;
    }

    hints() {
      return QUESTION_HINTS;
    }

    handle(intent) {
      this.#intentActions[intent]?.();
    }

    #open() {
      if (this.isOpen) return;
      if (document.activeElement instanceof HTMLIFrameElement) document.activeElement.blur();
      this.#chrome.show();
      this.#feedback.play(Cue.POPUP_OPEN);
    }

    #answer(answer) {
      this.#chrome.hide();
      this.#feedback.play(answer === "remember" ? Cue.SELECT : Cue.POPUP_CLOSE);
      browser.runtime.sendMessage({ passwordAnswer: answer }).catch(() => {});
    }

    #leave() {
      if (!this.isOpen) return;
      this.#chrome.hide();
      browser.runtime.sendMessage({ passwordQuestionLeft: true }).catch(() => {});
    }
  };
}
