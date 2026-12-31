{
  const INTERACTIVE_SELECTOR = [
    "a[href]",
    "button",
    "input",
    "select",
    "textarea",
    '[role="button"]',
    '[role="link"]',
    '[role="tab"]',
    '[role="menuitem"]',
    '[tabindex]:not([tabindex="-1"])',
  ].join(",");

  const WIDGET_SELECTOR = [
    INTERACTIVE_SELECTOR,
    "summary",
    '[role="checkbox"]',
    '[role="switch"]',
    '[role="radio"]',
    '[role="option"]',
    '[role="combobox"]',
    '[role="menuitemcheckbox"]',
    '[role="menuitemradio"]',
    '[role="treeitem"]',
  ].join(",");

  const MODAL_SELECTOR = '[role="dialog"], [aria-modal="true"]';
  const HIDDEN_FROM_USERS = '[aria-hidden="true"]';

  const hasArea = (rect) => rect.width > 0 && rect.height > 0;

  const isReachable = (element) => {
    const rect = element.getBoundingClientRect();
    const centerX = rect.left + rect.width / 2;
    const centerWithinViewportWidth = centerX >= 0 && centerX <= innerWidth;
    return hasArea(rect)
      && centerWithinViewportWidth
      && !element.disabled
      && !element.closest(HIDDEN_FROM_USERS)
      && getComputedStyle(element).visibility !== "hidden";
  };

  const isAroundAnother = (element, elements) =>
    elements.some((other) => other !== element && element.contains(other));

  const innermostOnly = (elements) => elements.filter((element) => !isAroundAnother(element, elements));

  KasualPad.isReachable = isReachable;

  KasualPad.firstReachable = (selector, scope = document) =>
    Array.from(scope.querySelectorAll(selector)).find(isReachable) ?? null;

  KasualPad.interactiveElementsIn = (scope, { actsOnItsOwn = () => false } = {}) => {
    const reachable = Array.from(scope.querySelectorAll(INTERACTIVE_SELECTOR)).filter(isReachable);
    return reachable.filter((element) => actsOnItsOwn(element) || !isAroundAnother(element, reachable));
  };

  const renderedChildrenOf = (element) => {
    if (element.shadowRoot) return element.shadowRoot.children;
    if (!(element instanceof HTMLSlotElement)) return element.children;
    const assigned = element.assignedElements({ flatten: true });
    return assigned.length > 0 ? assigned : element.children;
  };

  const rootOf = (scope) => (scope === document ? document.documentElement : scope);

  const renderedElementsIn = (scope) => {
    const found = [];
    const pending = [rootOf(scope)];
    while (pending.length > 0) {
      const element = pending.pop();
      found.push(element);
      pending.push(...Array.from(renderedChildrenOf(element)).reverse());
    }
    return found;
  };

  const LARGEST_CLICKABLE_SHARE_OF_THE_SCREEN = 0.5;

  const pointsAsClickable = (element) => getComputedStyle(element).cursor === "pointer";

  const isSmallEnoughToBeAControl = (element) => {
    const { width, height } = element.getBoundingClientRect();
    return width * height <= innerWidth * innerHeight * LARGEST_CLICKABLE_SHARE_OF_THE_SCREEN;
  };

  const clickableRootsIn = (scope) => {
    const found = [];
    const pending = [{ element: rootOf(scope), parentPoints: false }];
    while (pending.length > 0) {
      const { element, parentPoints } = pending.pop();
      const points = pointsAsClickable(element);
      if (points && !parentPoints && isSmallEnoughToBeAControl(element)) found.push(element);
      for (const child of renderedChildrenOf(element)) pending.push({ element: child, parentPoints: points });
    }
    return found;
  };

  const MODAL_DIALOG = "dialog:modal";

  KasualPad.widgetsIn = (scope, { isOutOfThePadsWay = () => false } = {}) => {
    const widgets = new Set(renderedElementsIn(scope).filter((element) => element.matches(WIDGET_SELECTOR)));
    const clickables = clickableRootsIn(scope).filter((element) => !widgets.has(element));
    const withinThePadsReach = [...widgets, ...clickables]
      .filter((element) => isReachable(element) && !isOutOfThePadsWay(element));
    return innermostOnly(withinThePadsReach);
  };

  KasualPad.renderedVideos = () =>
    renderedElementsIn(document).filter((element) => element instanceof HTMLVideoElement);

  KasualPad.firstRendered = (selector, scope = document) =>
    renderedElementsIn(scope).find((element) => element.matches(selector) && hasArea(element.getBoundingClientRect())) ?? null;

  KasualPad.framesIn = (scope) =>
    renderedElementsIn(scope).filter((element) => element instanceof HTMLIFrameElement && isReachable(element));

  KasualPad.topmostModalAcrossShadows = () => {
    const rendered = renderedElementsIn(document);
    const modalDialog = rendered.findLast((element) => element.matches(MODAL_DIALOG));
    if (modalDialog) return modalDialog;
    return rendered.findLast((element) => element.matches(MODAL_SELECTOR) && hasArea(element.getBoundingClientRect())) ?? null;
  };

  KasualPad.topmostModal = () =>
    Array.from(document.querySelectorAll(MODAL_SELECTOR))
      .filter((modal) => hasArea(modal.getBoundingClientRect()))
      .at(-1) ?? null;
}
