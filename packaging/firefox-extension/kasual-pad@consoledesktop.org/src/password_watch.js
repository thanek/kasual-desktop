{
  const LOOK_EVERY_MS = 250;

  const isPasswordField = (element) => element instanceof HTMLInputElement && element.type === "password";

  const isGoneFromSight = (field) => !field.isConnected || field.getClientRects().length === 0;

  KasualPad.PasswordWatch = class {
    #typedInto = new Set();
    #looking = null;

    constructor() {
      addEventListener("input", (event) => this.#noteTyping(event.composedPath()[0]), true);
      addEventListener("submit", (event) => this.#seeSubmitted(event.target), true);
      addEventListener("pagehide", () => this.#seeSubmitted(null));
    }

    #noteTyping(target) {
      if (!isPasswordField(target)) return;
      this.#typedInto.add(target);
      this.#looking ??= setInterval(() => this.#lookForGoneFields(), LOOK_EVERY_MS);
    }

    #lookForGoneFields() {
      for (const field of this.#typedInto) {
        if (isGoneFromSight(field)) this.#report(field);
      }
    }

    #seeSubmitted(form) {
      for (const field of this.#typedInto) {
        if (form === null || field.form === form) this.#report(field);
      }
    }

    #report(field) {
      this.#typedInto.delete(field);
      if (field.value !== "") {
        this.#typedInto.clear();
        browser.runtime.sendMessage({ passwordSubmitted: true }).catch(() => {});
      }
      if (this.#typedInto.size === 0) this.#stopLooking();
    }

    #stopLooking() {
      clearInterval(this.#looking);
      this.#looking = null;
    }
  };
}
