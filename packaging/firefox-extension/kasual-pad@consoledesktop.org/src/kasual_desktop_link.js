{
  KasualPad.KasualDesktopLink = class {
    #onChange;

    constructor(onChange) {
      this.#onChange = onChange;
    }

    start() {
      browser.runtime.onMessage.addListener(({ kasualDesktop }) => {
        if (kasualDesktop) this.#onChange(kasualDesktop);
      });
      browser.runtime.sendMessage({ askKasualDesktop: true })
        .then((reply) => reply?.kasualDesktop && this.#onChange(reply.kasualDesktop))
        .catch(() => {});
    }
  };
}
