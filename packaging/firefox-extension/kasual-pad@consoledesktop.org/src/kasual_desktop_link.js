{
  KasualPad.KasualDesktopLink = class {
    #onChange;
    #onPadFrame;

    constructor({ onChange, onPadFrame }) {
      this.#onChange = onChange;
      this.#onPadFrame = onPadFrame;
    }

    start() {
      browser.runtime.onMessage.addListener(({ kasualDesktop, padFrame }) => {
        if (kasualDesktop) this.#onChange(kasualDesktop);
        if (padFrame) this.#onPadFrame(padFrame);
      });
      browser.runtime.sendMessage({ askKasualDesktop: true })
        .then((reply) => reply?.kasualDesktop && this.#onChange(reply.kasualDesktop))
        .catch(() => {});
    }
  };
}
