KasualPad.ABOVE_EVERYTHING = "2147483647";

KasualPad.element = (tag, className, text = "") => {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
};

{
  const OVERLAY_RESET = {
    margin: "0",
    padding: "0",
    border: "none",
    background: "transparent",
    overflow: "visible",
  };

  const showOnTheTopLayer = (node) => {
    if (!node.popover) {
      node.popover = "manual";
      for (const [property, value] of Object.entries(OVERLAY_RESET)) {
        if (!node.style[property]) node.style[property] = value;
      }
    }
    node.showPopover();
  };

  KasualPad.keepInOverlayRoot = (node) => {
    const root = document.fullscreenElement ?? document.documentElement;
    if (node.parentNode !== root) root.append(node);
    if (!node.matches(":popover-open")) showOnTheTopLayer(node);
  };

  KasualPad.raiseInOverlay = (node) => {
    if (!node.matches(":popover-open")) return;
    node.hidePopover();
    node.showPopover();
  };
}
