{
  const HOLDS_THE_PAD = "kasualPadHoldsThePad";
  const ASKS_FOR_THE_PAD = "kasualPadAsksForThePad";

  const isFrame = (element) => element instanceof HTMLIFrameElement || element instanceof HTMLFrameElement;
  const carries = (event, field) => typeof event.data === "object" && event.data !== null && field in event.data;

  KasualPad.FrameHandover = class {
    #grantedByTheParent = window === top;
    #frameHoldingThePad = null;

    constructor() {
      addEventListener("message", this.#follow);
      if (window !== top) parent.postMessage({ [ASKS_FOR_THE_PAD]: true }, "*");
    }

    ownsThePad() {
      const active = document.activeElement;
      const frame = isFrame(active) ? active : null;
      if (frame !== this.#frameHoldingThePad) this.#handOverTo(frame);
      return this.#grantedByTheParent && frame === null;
    }

    #handOverTo(frame) {
      this.#tell(this.#frameHoldingThePad, false);
      this.#frameHoldingThePad = frame;
      this.#tell(frame, this.#grantedByTheParent);
    }

    #tell(frame, holds) {
      frame?.contentWindow?.postMessage({ [HOLDS_THE_PAD]: holds }, "*");
    }

    #follow = (event) => {
      if (event.source === parent && carries(event, HOLDS_THE_PAD)) {
        this.#grantedByTheParent = event.data[HOLDS_THE_PAD] === true;
        this.#tell(this.#frameHoldingThePad, this.#grantedByTheParent);
      } else if (event.source === this.#frameHoldingThePad?.contentWindow && carries(event, ASKS_FOR_THE_PAD)) {
        this.#tell(this.#frameHoldingThePad, this.#grantedByTheParent);
      }
    };
  };
}
