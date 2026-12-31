{
  const BARELY_VISIBLE = 0.1;
  const OFTEN_DRAWN_BY_ITS_SURROUNDINGS = 'input[type="radio"], input[type="checkbox"], select';

  const parentAcrossShadows = (node) => node.assignedSlot ?? node.parentElement ?? node.getRootNode().host ?? null;

  const selfAndAncestors = (element) => {
    const chain = [];
    for (let node = element; node; node = parentAcrossShadows(node)) chain.push(node);
    return chain;
  };

  const topmostAt = ({ clientX, clientY }) => {
    let hit = document.elementFromPoint(clientX, clientY);
    while (hit?.shadowRoot) {
      const inner = hit.shadowRoot.elementFromPoint(clientX, clientY);
      if (!inner || inner === hit) break;
      hit = inner;
    }
    return hit;
  };

  const middleOf = (element) => {
    const rect = element.getBoundingClientRect();
    return { clientX: rect.left + rect.width / 2, clientY: rect.top + rect.height / 2 };
  };

  const isFadedOut = (element) =>
    selfAndAncestors(element).reduce((opacity, node) => opacity * getComputedStyle(node).opacity, 1) < BARELY_VISIBLE;

  const isOnTop = (element) => {
    const hit = topmostAt(middleOf(element));
    return hit !== null && selfAndAncestors(hit).includes(element);
  };

  const isDrawnByItsSurroundings = (element) =>
    element.matches(OFTEN_DRAWN_BY_ITS_SURROUNDINGS) && getComputedStyle(element).opacity < BARELY_VISIBLE;

  const whatDraws = (element) =>
    (isDrawnByItsSurroundings(element) ? element.closest("label") ?? parentAcrossShadows(element) ?? element : element);

  KasualPad.topmostAt = topmostAt;
  KasualPad.whatDraws = whatDraws;
  KasualPad.isFadedOut = isFadedOut;

  KasualPad.isInSight = (element) => isOnTop(element) && !isFadedOut(whatDraws(element));

  KasualPad.isOffTheScreen = (element) => {
    const { clientX, clientY } = middleOf(element);
    return clientX < 0 || clientY < 0 || clientX >= innerWidth || clientY >= innerHeight;
  };

  KasualPad.containsAcrossShadows = (container, element) => selfAndAncestors(element).includes(container);

  KasualPad.closestAcrossShadows = (element, selector) =>
    selfAndAncestors(element).find((node) => node.matches(selector)) ?? null;

  KasualPad.closestAround = (elements) => {
    const [first, ...others] = elements.map(selfAndAncestors);
    return first.find((ancestor) => others.every((chain) => chain.includes(ancestor)));
  };
}
