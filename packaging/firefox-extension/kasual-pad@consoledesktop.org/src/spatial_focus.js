{
  const { Intent } = KasualPad;

  const CROSS_AXIS_PENALTY = 3;
  const MIN_STEP_PX = 1;
  const COMFORT_MARGIN_RATIO = 0.2;
  const READING_STEP_RATIO = 0.6;
  const SCROLL = true;
  const STAY_PUT = false;
  const DISMISSED_OVERLAY_CLOSES_WITHIN_MS = 1000;
  const FOCUS_MARK = "data-kasual-pad-focus";

  const centerOf = (rect) => ({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 });
  const centerOfElement = (element) => centerOf(element.getBoundingClientRect());

  const OFFSETS_TOWARDS = {
    [Intent.UP]: (from, to) => ({ along: from.y - to.y, across: Math.abs(from.x - to.x) }),
    [Intent.DOWN]: (from, to) => ({ along: to.y - from.y, across: Math.abs(from.x - to.x) }),
    [Intent.LEFT]: (from, to) => ({ along: from.x - to.x, across: Math.abs(from.y - to.y) }),
    [Intent.RIGHT]: (from, to) => ({ along: to.x - from.x, across: Math.abs(from.y - to.y) }),
  };

  const gapBetween = (point, low, high) => Math.max(0, low - point, point - high);

  const EDGE_OFFSETS_TOWARDS = {
    [Intent.UP]: (from, to) => ({ along: from.y - to.bottom, across: gapBetween(from.x, to.left, to.right) }),
    [Intent.DOWN]: (from, to) => ({ along: to.top - from.y, across: gapBetween(from.x, to.left, to.right) }),
    [Intent.LEFT]: (from, to) => ({ along: from.x - to.right, across: gapBetween(from.y, to.top, to.bottom) }),
    [Intent.RIGHT]: (from, to) => ({ along: to.left - from.x, across: gapBetween(from.y, to.top, to.bottom) }),
  };

  const scoreOfStep = ({ along, across }) => (along >= MIN_STEP_PX ? along + across * CROSS_AXIS_PENALTY : Infinity);

  const lowestScoring = (candidates, scoreOf) => {
    let best = null;
    let bestScore = Infinity;
    for (const candidate of candidates) {
      const score = scoreOf(candidate);
      if (score < bestScore) {
        best = candidate;
        bestScore = score;
      }
    }
    return best;
  };

  const nearestCenterTowards = (origin, candidates, direction, positionOf) =>
    lowestScoring(candidates, (candidate) =>
      scoreOfStep(OFFSETS_TOWARDS[direction](origin, positionOf(candidate))));

  const nearestEdgeTowards = (origin, candidates, direction) =>
    lowestScoring(candidates, (candidate) =>
      scoreOfStep(EDGE_OFFSETS_TOWARDS[direction](origin, candidate.getBoundingClientRect())));

  const nearestTo = (point, candidates) =>
    lowestScoring(candidates, (candidate) => {
      const center = centerOfElement(candidate);
      return Math.hypot(center.x - point.x, center.y - point.y);
    });

  const firstInViewport = (candidates) =>
    candidates
      .map((element) => ({ element, rect: element.getBoundingClientRect() }))
      .filter(({ rect }) => rect.top >= 0 && rect.top < innerHeight)
      .sort((a, b) => a.rect.top - b.rect.top || a.rect.left - b.rect.left)
      .at(0)?.element ?? null;

  const scrollsTheWholeWindow = (element) =>
    element === document.body && getComputedStyle(document.documentElement).overflowY === "visible";

  const canScrollVertically = (element) => {
    if (scrollsTheWholeWindow(element)) return false;
    const { overflowY } = getComputedStyle(element);
    return (overflowY === "auto" || overflowY === "scroll") && element.scrollHeight > element.clientHeight;
  };

  const parentAcrossShadows = (node) => node.parentElement ?? node.getRootNode().host ?? null;

  const verticalScrollerOf = (element) => {
    for (let ancestor = parentAcrossShadows(element); ancestor; ancestor = parentAcrossShadows(ancestor)) {
      if (canScrollVertically(ancestor)) return ancestor;
    }
    return document.scrollingElement;
  };

  const pageContent = () => document.querySelector("main") ?? document.body;

  const isOffScreen = (element) => {
    const rect = element.getBoundingClientRect();
    return rect.bottom <= 0 || rect.top >= innerHeight;
  };

  const readingStep = () => innerHeight * READING_STEP_RATIO;

  const READING_STEP_TOWARDS = {
    [Intent.UP]: -1,
    [Intent.DOWN]: +1,
  };

  const SCREEN_EDGE_BEHIND = {
    [Intent.UP]: () => innerHeight,
    [Intent.DOWN]: () => 0,
  };

  const distanceBeyondTheScreen = (element, direction) => {
    const rect = element.getBoundingClientRect();
    return direction === Intent.DOWN ? rect.bottom - innerHeight : -rect.top;
  };

  const canScrollFurther = (scroller, direction) => {
    if (direction === Intent.UP) return scroller.scrollTop > 0;
    return scroller.scrollTop + scroller.clientHeight < scroller.scrollHeight - MIN_STEP_PX;
  };

  const startOfMiddleRow = () => ({ x: 0, y: innerHeight / 2 });

  const staysPutWhenScrolled = (element) => {
    for (let node = element; node; node = parentAcrossShadows(node)) {
      if (getComputedStyle(node).position === "fixed") return true;
    }
    return false;
  };

  const keepComfortablyVisible = (element) => {
    if (staysPutWhenScrolled(element)) {
      element.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
      return;
    }
    const rect = element.getBoundingClientRect();
    const margin = innerHeight * COMFORT_MARGIN_RATIO;
    const tooCloseToEdge = rect.top < margin || rect.bottom > innerHeight - margin;
    if (tooCloseToEdge) {
      verticalScrollerOf(element).scrollBy({ top: centerOf(rect).y - innerHeight / 2, behavior: "instant" });
    }
  };

  KasualPad.SpatialFocus = class {
    #site;
    #feedback;
    #scope = document;
    #current = null;
    #pageFocusSeen = null;
    #lastKnownCenter = null;
    #column = null;
    #pageFocusBeforeLeaving = { element: null, center: null };
    #dismissedScope = null;
    #dismissedAt = 0;

    constructor(site, feedback) {
      this.#site = site;
      this.#feedback = feedback;
    }

    get current() {
      return this.#current?.isConnected ? this.#current : null;
    }

    get isInOverlay() {
      return this.#scope !== null && this.#scope !== document;
    }

    followScope() {
      const scope = this.#scopeStillOnScreen();
      if (scope !== this.#scope) this.#switchTo(scope);
      else if (scope) this.#keepAnchored();
    }

    diagnostics() {
      const candidateCount = this.#scope ? this.#candidates().length : 0;
      return [
        `focus: ${KasualPad.describeElement(this.#current)}`,
        `scope: ${KasualPad.describeElement(this.#scope)} (${candidateCount} candidates)`,
      ];
    }

    leaveOverlay() {
      if (!this.isInOverlay) return;
      this.#dismissedScope = this.#scope;
      this.#dismissedAt = performance.now();
      this.#leaveTo(null);
    }

    move(direction) {
      if (!this.#scope) return;
      const origin = this.current;
      const keepsToSection = origin && KasualPad.isHorizontal(direction);
      const candidates = this.#candidates().filter((element) =>
        element !== this.#current && (!keepsToSection || this.#site.sameSection(origin, element)));
      const from = this.#movesFrom(direction);
      const nearestTowards = this.#site.hasFreeFormLayout() ? nearestEdgeTowards : nearestCenterTowards;
      const target = from ? nearestTowards(from, candidates, direction, this.#positionOf) : firstInViewport(candidates);
      if (this.#readsOnBefore(target, direction)) this.scrollBy(READING_STEP_TOWARDS[direction] * readingStep());
      else if (target) this.#stepTo(target, from, direction);
    }

    scrollBy(pixels) {
      if (!this.#scope) return;
      verticalScrollerOf(this.current ?? document.body).scrollBy({ top: pixels, behavior: "instant" });
      if (!this.current || isOffScreen(this.current)) this.#reanchorOnScreenNear(startOfMiddleRow());
    }

    scrollToTop() {
      verticalScrollerOf(pageContent()).scrollTo({ top: 0, behavior: "instant" });
    }

    jumpTo(element) {
      this.#focus(element, SCROLL);
      this.#feedback.play(KasualPad.Cue.CURSOR);
    }

    focusOn(element) {
      this.#focus(element, SCROLL);
    }

    pointAt(element) {
      this.#current?.removeAttribute(FOCUS_MARK);
      element.setAttribute(FOCUS_MARK, "");
      this.#current = element;
      this.#lastKnownCenter = this.#positionOf(element);
      this.#column = null;
    }

    activate() {
      const { current } = this;
      if (!current) return;
      this.#feedback.play(KasualPad.Cue.SELECT);
      this.#site.activate(current);
    }

    #positionOf = (element) => ({
      x: centerOfElement(element).x,
      y: centerOfElement(this.#site.cardAround(element) ?? element).y,
    });

    #movesFrom(direction) {
      if (!this.#lastKnownCenter || !this.#keepsToColumn(direction)) return this.#lastKnownCenter;
      const readerLeftTheFocusBehind = this.current && isOffScreen(this.current);
      return {
        x: this.#columnWithin(this.current),
        y: readerLeftTheFocusBehind ? SCREEN_EDGE_BEHIND[direction]() : this.#lastKnownCenter.y,
      };
    }

    #keepsToColumn(direction) {
      return this.#site.hasFreeFormLayout() && direction in SCREEN_EDGE_BEHIND;
    }

    #columnWithin(element) {
      const column = this.#column ?? this.#lastKnownCenter.x;
      if (!element) return column;
      const rect = element.getBoundingClientRect();
      return Math.min(Math.max(column, rect.left), rect.right);
    }

    #stepTo(target, from, direction) {
      this.jumpTo(this.current ? this.#site.landingFor(this.current, target) : target);
      if (from && this.#keepsToColumn(direction)) this.#column = from.x;
    }

    #readsOnBefore(target, direction) {
      if (!this.#site.hasFreeFormLayout() || !(direction in READING_STEP_TOWARDS)) return false;
      const tooFar = !target || distanceBeyondTheScreen(target, direction) > readingStep();
      return tooFar && canScrollFurther(verticalScrollerOf(this.current ?? document.body), direction);
    }

    #scopeStillOnScreen() {
      const scope = this.#site.focusScope();
      if (scope === this.#dismissedScope && this.#isDismissedOverlayStillClosing()) return null;
      this.#dismissedScope = null;
      return scope;
    }

    #isDismissedOverlayStillClosing() {
      return performance.now() - this.#dismissedAt < DISMISSED_OVERLAY_CLOSES_WITHIN_MS;
    }

    #candidates() {
      return this.#site.navigableIn(this.#scope);
    }

    #switchTo(scope) {
      if (scope === document) this.#returnToPage();
      else if (scope) this.#enter(scope);
      else this.#leaveTo(null);
    }

    #enter(scope) {
      const entry = this.#site.primaryActionIn(scope) ?? firstInViewport(this.#site.navigableIn(scope));
      if (!entry) return;
      this.#leaveTo(scope);
      this.#focus(entry, SCROLL);
      this.#feedback.play(KasualPad.Cue.POPUP_OPEN);
    }

    #leaveTo(scope) {
      if (this.#scope === document) {
        this.#pageFocusBeforeLeaving = { element: this.#current, center: this.#lastKnownCenter };
      }
      this.#scope = scope;
      if (!scope) this.#forget();
    }

    #returnToPage() {
      const { element, center } = this.#pageFocusBeforeLeaving;
      this.#scope = document;
      if (element?.isConnected) this.#focus(element, SCROLL);
      else if (center) this.#reanchorNear(center);
      else this.#forget();
    }

    #keepAnchored() {
      if (this.#pageMovedFocusToCandidate()) {
        this.#focus(document.activeElement, STAY_PUT);
        return;
      }
      if (!this.#current) return;
      if (this.#current.isConnected && KasualPad.isReachable(this.#current)) {
        this.#lastKnownCenter = this.#positionOf(this.#current);
        if (this.#overlayTookFocusFromItsItem()) this.#takePageFocus(this.#current);
      } else {
        this.#reanchorNear(this.#lastKnownCenter);
      }
    }

    #overlayTookFocusFromItsItem() {
      const active = document.activeElement;
      return this.isInOverlay
        && active !== document.body
        && active !== this.#current
        && active?.contains(this.#current) === true;
    }

    #pageMovedFocusToCandidate() {
      const active = document.activeElement;
      if (active === this.#pageFocusSeen) return false;
      this.#pageFocusSeen = active;
      return active !== this.#current
        && active !== document.body
        && this.#scope.contains(active)
        && this.#candidates().includes(active);
    }

    #reanchorOnScreenNear(point) {
      const nearest = nearestTo(point, this.#candidates().filter((element) => !isOffScreen(element)));
      if (nearest) this.#focus(nearest, STAY_PUT);
    }

    #reanchorNear(point) {
      const nearest = nearestTo(point, this.#candidates());
      if (nearest) this.#focus(nearest, STAY_PUT);
    }

    #focus(element, scroll) {
      const leaving = document.activeElement;
      if (leaving && leaving !== element) this.#site.letGoOf(leaving);
      this.#takePageFocus(element);
      if (scroll) keepComfortablyVisible(element);
      this.pointAt(element);
    }

    #takePageFocus(element) {
      if (!this.#site.mustNoticeBlurBeforeFocus()) {
        element.focus({ preventScroll: true });
        return;
      }
      if (document.activeElement !== element) document.activeElement?.blur();
      queueMicrotask(() => {
        if (this.#current === element) element.focus({ preventScroll: true });
      });
    }

    #forget() {
      this.#current?.removeAttribute(FOCUS_MARK);
      this.#current?.blur();
      this.#current = null;
      this.#lastKnownCenter = null;
    }
  };
}
