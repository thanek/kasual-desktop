{
  const HOLDS_THE_PAD = "kasualPadHoldsThePad";
  const ASKS_FOR_THE_PAD = "kasualPadAsksForThePad";

  const isFrame = (element) => element instanceof HTMLIFrameElement || element instanceof HTMLFrameElement;
  const isFrameOnThePage = (element) => isFrame(element) && element.isConnected;
  const carries = (event, field) => typeof event.data === "object" && event.data !== null && field in event.data;

  KasualPad.FrameHandover = class {
    #grantedByTheParent = window === top;
    #frameHoldingThePad = null;
    #onGranted;

    constructor({ onGranted = () => {} } = {}) {
      this.#onGranted = onGranted;
      addEventListener("message", this.#follow);
      if (window !== top) parent.postMessage({ [ASKS_FOR_THE_PAD]: true }, "*");
    }

    get frameHoldingThePad() {
      return this.#frameHoldingThePad;
    }

    ownsThePad({ evenOverAFrame = false, focused = null } = {}) {
      const frame = evenOverAFrame ? null : [document.activeElement, focused].find(isFrameOnThePage) ?? null;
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
        const granted = event.data[HOLDS_THE_PAD] === true;
        if (granted && !this.#grantedByTheParent) this.#onGranted();
        this.#grantedByTheParent = granted;
        this.#tell(this.#frameHoldingThePad, this.#grantedByTheParent);
      } else if (event.source === this.#frameHoldingThePad?.contentWindow && carries(event, ASKS_FOR_THE_PAD)) {
        this.#tell(this.#frameHoldingThePad, this.#grantedByTheParent);
      }
    };
  };
}
