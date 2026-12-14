{
  const LOOK_EVERY_MS = 250;

  const isPasswordField = (element) => element instanceof HTMLInputElement && element.type === "password";

  const isGoneFromSight = (field) => !field.isConnected || field.getClientRects().length === 0;

  const isFilledByFirefox = (field) => field.matches(":autofill");

  const letFirefoxSeeItLeave = (field) => {
    if (!field.isConnected) return;
    const { parentNode, nextSibling } = field;
    field.remove();
    parentNode.insertBefore(field, nextSibling);
  };

  KasualPad.PasswordWatch = class {
    #typedInto = new Map();
    #looking = null;

    constructor() {
      addEventListener("input", (event) => this.#noteTyping(event.composedPath()[0]), true);
      addEventListener("submit", (event) => this.#seeSubmitted(event.target), true);
      addEventListener("pagehide", () => this.#seeSubmitted(null));
    }

    #noteTyping(target) {
      if (!isPasswordField(target)) return;
      this.#typedInto.set(target, false);
      setTimeout(() => this.#seeWhoFilled(target));
      this.#looking ??= setInterval(() => this.#lookForGoneFields(), LOOK_EVERY_MS);
    }

    #seeWhoFilled(field) {
      if (this.#typedInto.has(field)) this.#typedInto.set(field, isFilledByFirefox(field));
    }

    #lookForGoneFields() {
      for (const field of this.#typedInto.keys()) {
        if (isGoneFromSight(field) && this.#report(field)) letFirefoxSeeItLeave(field);
      }
    }

    #seeSubmitted(form) {
      for (const field of this.#typedInto.keys()) {
        if (form === null || field.form === form) this.#report(field);
      }
    }

    #report(field) {
      const filledByFirefox = field.isConnected ? isFilledByFirefox(field) : this.#typedInto.get(field);
      this.#typedInto.delete(field);
      const worthAsking = field.value !== "" && !filledByFirefox;
      if (worthAsking) {
        this.#typedInto.clear();
        browser.runtime.sendMessage({ passwordSubmitted: true }).catch(() => {});
      }
      if (this.#typedInto.size === 0) this.#stopLooking();
      return worthAsking;
    }

    #stopLooking() {
      clearInterval(this.#looking);
      this.#looking = null;
    }
  };
}
