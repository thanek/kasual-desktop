{
  KasualPad.KasualDesktopLink = class {
    #onChange;
    #onPadFrame;
    #onHoldConfirmed;

    constructor({ onChange, onPadFrame, onHoldConfirmed = () => {} }) {
      this.#onChange = onChange;
      this.#onPadFrame = onPadFrame;
      this.#onHoldConfirmed = onHoldConfirmed;
    }

    start() {
      browser.runtime.onMessage.addListener(({ kasualDesktop, padFrame, stillHeld }) => {
        if (kasualDesktop) this.#onChange(kasualDesktop);
        if (padFrame) this.#onPadFrame(padFrame);
        if (stillHeld) this.#onHoldConfirmed();
      });
      browser.runtime.sendMessage({ askKasualDesktop: true })
        .then((reply) => reply?.kasualDesktop && this.#onChange(reply.kasualDesktop))
        .catch(() => {});
    }
  };
}
