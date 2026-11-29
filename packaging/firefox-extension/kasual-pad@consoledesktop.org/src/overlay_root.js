KasualPad.ABOVE_EVERYTHING = "2147483647";

KasualPad.element = (tag, className, text = "") => {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
};

KasualPad.keepInOverlayRoot = (node) => {
  const root = document.fullscreenElement ?? document.documentElement;
  if (node.parentNode !== root) root.append(node);
};
