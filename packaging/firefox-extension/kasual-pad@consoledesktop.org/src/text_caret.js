{
  const { Intent } = KasualPad;

  const lineStartBefore = (text, index) => text.lastIndexOf("\n", index - 1) + 1;

  const lineEndFrom = (text, index) => {
    const end = text.indexOf("\n", index);
    return end < 0 ? text.length : end;
  };

  const onLineAbove = (text, caret) => {
    const start = lineStartBefore(text, caret);
    if (start === 0) return 0;
    const aboveStart = lineStartBefore(text, start - 1);
    return Math.min(aboveStart + (caret - start), start - 1);
  };

  const onLineBelow = (text, caret) => {
    const end = lineEndFrom(text, caret);
    if (end === text.length) return text.length;
    const belowStart = end + 1;
    return Math.min(belowStart + (caret - lineStartBefore(text, caret)), lineEndFrom(text, belowStart));
  };

  const STEPS = {
    [Intent.CARET_LEFT]: (_text, caret) => Math.max(0, caret - 1),
    [Intent.CARET_RIGHT]: (text, caret) => Math.min(text.length, caret + 1),
    [Intent.CARET_UP]: onLineAbove,
    [Intent.CARET_DOWN]: onLineBelow,
  };

  KasualPad.isCaretStep = (intent) => intent in STEPS;

  KasualPad.TextCaret = class {
    #text;
    #caret;

    constructor(text) {
      this.#text = text;
      this.#caret = text.length;
    }

    get text() {
      return this.#text;
    }

    get caret() {
      return this.#caret;
    }

    insert(typed) {
      this.#text = this.#text.slice(0, this.#caret) + typed + this.#text.slice(this.#caret);
      this.#caret += typed.length;
    }

    deleteBefore() {
      if (this.#caret === 0) return false;
      this.#text = this.#text.slice(0, this.#caret - 1) + this.#text.slice(this.#caret);
      this.#caret -= 1;
      return true;
    }

    step(intent) {
      const moved = STEPS[intent](this.#text, this.#caret);
      if (moved === this.#caret) return false;
      this.#caret = moved;
      return true;
    }
  };
}
