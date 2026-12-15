{
  const { Intent, Cue, Hints, element } = KasualPad;

  const TOP = "35vh";
  const STYLE = `
    .question { color: white; font-weight: bold; text-align: center; overflow-wrap: anywhere; }
    .details { display: flex; flex-direction: column; gap: 8px; text-align: center; }
    .details:empty { display: none; }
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

  const YES = true;
  const NO = false;

  const QUESTION_HINTS = Hints.screen({
    directions: [Intent.LEFT, Intent.RIGHT],
    actions: [Hints.action("A", "select"), Hints.action("B", "no")],
  });

  KasualPad.YesNoQuestion = class {
    #chrome = new KasualPad.ChromePanel(TOP, STYLE);
    #feedback;
    #question = element("div", "question");
    #details = element("div", "details");
    #buttons = new Map([
      [YES, element("div", "answer", `✔  ${browser.i18n.getMessage("yes")}`)],
      [NO, element("div", "answer", `✘  ${browser.i18n.getMessage("no")}`)],
    ]);
    #chosen = YES;
    #onAnswer = null;

    #intentActions = {
      [Intent.LEFT]: () => this.#choose(YES),
      [Intent.RIGHT]: () => this.#choose(NO),
      [Intent.SELECT]: () => this.#answer(this.#chosen),
      [Intent.CANCEL]: () => this.#answer(NO),
    };

    constructor(feedback) {
      this.#feedback = feedback;
      const answers = element("div", "answers");
      answers.append(...this.#buttons.values());
      this.#chrome.panel.append(this.#question, this.#details, answers);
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

    ask({ question, details = [], suggested, onAnswer }) {
      this.#question.textContent = question;
      this.#details.replaceChildren(...details.map((detail) => element("div", "", detail)));
      this.#onAnswer = onAnswer;
      this.#show(suggested);
      if (this.isOpen) return;
      this.#chrome.show();
      this.#chrome.takeTheKeyboard();
      this.#feedback.play(Cue.POPUP_OPEN);
    }

    withdraw() {
      this.#chrome.hide();
    }

    #choose(answer) {
      if (answer === this.#chosen) return;
      this.#show(answer);
      this.#feedback.play(Cue.CURSOR);
    }

    #show(chosen) {
      this.#chosen = chosen;
      for (const [answer, button] of this.#buttons) button.classList.toggle("chosen", answer === chosen);
    }

    #answer(answer) {
      this.#chrome.hide();
      this.#feedback.play(answer === YES ? Cue.SELECT : Cue.POPUP_CLOSE);
      this.#onAnswer(answer);
    }
  };
}
