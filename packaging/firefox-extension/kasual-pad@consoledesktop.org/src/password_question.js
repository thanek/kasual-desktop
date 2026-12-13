{
  const { Intent, Cue, Hints, element } = KasualPad;

  const TOP = "35vh";
  const STYLE = `
    .question { color: white; font-weight: bold; text-align: center; }
    .answers { display: flex; justify-content: center; gap: 20px; padding-top: 8px; }
    .answer {
      min-width: 200px;
      padding: 18px 32px;
      border-radius: 16px;
      background: #434c5e;
      color: #eceff4;
      text-align: center;
    }
    .answer.chosen { background: #88c0d0; color: #2e3440; font-weight: bold; }
  `;

  const ANSWERS = Object.freeze([
    { answer: "remember", label: "✔  ", message: "yes" },
    { answer: "notNow", label: "✘  ", message: "no" },
  ]);
  const YES = 0;
  const NO = 1;

  const QUESTION_HINTS = Hints.screen({
    directions: [Intent.LEFT, Intent.RIGHT],
    actions: [Hints.action("A", "select"), Hints.action("B", "no")],
  });

  KasualPad.PasswordQuestion = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #feedback;
    #buttons = ANSWERS.map(({ label, message }) => element("div", "answer", label + browser.i18n.getMessage(message)));
    #chosen = YES;

    #intentActions = {
      [Intent.LEFT]: () => this.#choose(YES),
      [Intent.RIGHT]: () => this.#choose(NO),
      [Intent.SELECT]: () => this.#answer(ANSWERS[this.#chosen].answer),
      [Intent.CANCEL]: () => this.#answer(ANSWERS[NO].answer),
    };

    constructor(feedback) {
      this.#feedback = feedback;
      const answers = element("div", "answers");
      answers.append(...this.#buttons);
      this.#chrome.panel.append(element("div", "question", browser.i18n.getMessage("passwordQuestion")), answers);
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
      this.#show(YES);
      this.#chrome.show();
      this.#feedback.play(Cue.POPUP_OPEN);
    }

    #choose(index) {
      if (index === this.#chosen) return;
      this.#show(index);
      this.#feedback.play(Cue.CURSOR);
    }

    #show(index) {
      this.#chosen = index;
      this.#buttons.forEach((button, at) => button.classList.toggle("chosen", at === index));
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
