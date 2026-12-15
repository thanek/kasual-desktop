{
  const { ABOVE_EVERYTHING } = KasualPad;

  const GAP_PX = 4;

  const RING_STYLE = {
    position: "fixed",
    right: "auto",
    bottom: "auto",
    zIndex: ABOVE_EVERYTHING,
    pointerEvents: "none",
    boxSizing: "border-box",
    border: "3px solid #88c0d0",
    borderRadius: "8px",
    boxShadow: "0 0 0 2px rgba(46, 52, 64, 0.8), inset 0 0 0 2px rgba(46, 52, 64, 0.8)",
    transition: "left 80ms, top 80ms, width 80ms, height 80ms",
  };

  KasualPad.FocusRing = class {
    #ring = document.createElement("div");

    constructor() {
      Object.assign(this.#ring.style, RING_STYLE);
    }

    follow(element) {
      if (!element || !KasualPad.isReachable(element)) {
        this.#ring.remove();
        return;
      }
      const rect = KasualPad.whatDraws(element).getBoundingClientRect();
      Object.assign(this.#ring.style, {
        left: `${rect.left - GAP_PX}px`,
        top: `${rect.top - GAP_PX}px`,
        width: `${rect.width + 2 * GAP_PX}px`,
        height: `${rect.height + 2 * GAP_PX}px`,
      });
      KasualPad.keepInOverlayRoot(this.#ring);
    }

    raise() {
      KasualPad.raiseInOverlay(this.#ring);
    }
  };
}
