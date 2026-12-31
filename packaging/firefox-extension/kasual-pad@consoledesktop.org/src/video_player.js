{
  const { Intent, PlayerButtons, PlayerHints } = KasualPad;

  const LOOK_EVERY_MS = 200;
  const COVERED_SHARE_OF_THE_SCREEN = 0.9;
  const LARGEST_BUTTON_SHARE_OF_THE_SCREEN = 0.5;
  const LINKS_OF_A_WEB_PAGE = 3;
  const CONTROLS_GIVE_UP_AFTER_MS = 2000;
  const PANEL_OPENS_WITHIN_MS = 1000;
  const LEAVE_BUTTON_SHOWS_WITHIN_MS = 1500;
  const SEEK_S = 10;
  const LONG_SEEK_S = 30;
  const VOLUME_STEP = 0.05;
  const POINTER_NUDGE_PX = 24;
  const PICKED = ':checked, [aria-checked="true"], [aria-selected="true"], [aria-current="true"]';

  const isTheTopFrame = window === top;

  const coversTheScreen = (element) => {
    const { left, top: above, right, bottom } = element.getBoundingClientRect();
    const width = Math.min(right, innerWidth) - Math.max(left, 0);
    const height = Math.min(bottom, innerHeight) - Math.max(above, 0);
    return width >= innerWidth * COVERED_SHARE_OF_THE_SCREEN && height >= innerHeight * COVERED_SHARE_OF_THE_SCREEN;
  };

  const isShown = (video) => getComputedStyle(video).visibility === "visible" && !KasualPad.isFadedOut(video);

  const notBehind = (modal, videos) => {
    const inTheModal = videos.filter((video) => modal !== null && KasualPad.containsAcrossShadows(modal, video));
    return inTheModal.length > 0 ? inTheModal : videos;
  };

  const videoCoveringTheScreen = (modal) => {
    const covering = notBehind(modal, KasualPad.renderedVideos())
      .filter((video) => coversTheScreen(video) && isShown(video));
    return covering.find((video) => !video.paused) ?? covering.at(-1) ?? null;
  };

  const isSmallEnoughToBeAButton = (element) => {
    const { width, height } = element.getBoundingClientRect();
    return width * height <= innerWidth * innerHeight * LARGEST_BUTTON_SHARE_OF_THE_SCREEN;
  };

  const widgetsInSight = (isOutOfThePadsWay) => KasualPad.widgetsIn(document, { isOutOfThePadsWay })
    .filter((widget) => isSmallEnoughToBeAButton(widget) && KasualPad.isInSight(widget));

  const belongToAWebPage = (widgets) =>
    widgets.some(KasualPad.isTextInput)
    || widgets.filter((widget) => widget.matches("a[href]")).length >= LINKS_OF_A_WEB_PAGE;

  const isInFrontOf = (video, modal) => modal !== null && !modal.contains(video) && KasualPad.isInSight(modal);

  const within = (low, value, high) => Math.min(Math.max(value, low), high);

  KasualPad.VideoPlayer = class {
    #uncoverTheControls;
    #closeThePanelOpenedBy;
    #findThePanelOfTheSite;
    #leavesTheWayOfTheSite;
    #isOutOfThePadsWay;
    #panelOfTheSite = null;
    #video = null;
    #isOpen = false;
    #heard = new WeakSet();
    #buttons = [];
    #lookedAt = -Infinity;
    #controlsOpen = false;
    #controlsSeenAt = 0;
    #pointerNudge = POINTER_NUDGE_PX;
    #panelOpener = null;
    #isLeaving = false;

    #anytimeActions = {
      [Intent.VOLUME_DOWN]: () => this.#changeVolume(-VOLUME_STEP),
      [Intent.VOLUME_UP]: () => this.#changeVolume(+VOLUME_STEP),
      [Intent.ACTIONS]: () => PlayerButtons.skipAmong(this.#buttons)?.click(),
    };

    #watchingActions = {
      ...this.#anytimeActions,
      [Intent.SELECT]: () => this.#playOrPause(),
      [Intent.LEFT]: () => this.#seek(-SEEK_S),
      [Intent.RIGHT]: () => this.#seek(+SEEK_S),
      [Intent.SECTION_PREV]: () => this.#seek(-LONG_SEEK_S),
      [Intent.SECTION_NEXT]: () => this.#seek(+LONG_SEEK_S),
      [Intent.UP]: () => this.#openControls(),
      [Intent.DOWN]: () => this.#openControls(),
      [Intent.CANCEL]: () => this.#leave(),
    };

    #controlsActions = {
      ...this.#anytimeActions,
      [Intent.CANCEL]: () => this.#closeThePanelOrTheControls(),
    };

    constructor({ uncoverTheControls, closeThePanelOpenedBy, findThePanel, leave, isOutOfThePadsWay }) {
      this.#uncoverTheControls = uncoverTheControls;
      this.#closeThePanelOpenedBy = closeThePanelOpenedBy;
      this.#findThePanelOfTheSite = findThePanel;
      this.#leavesTheWayOfTheSite = leave;
      this.#isOutOfThePadsWay = isOutOfThePadsWay;
    }

    get isOpen() {
      return this.#isOpen;
    }

    get coversThePage() {
      return this.#video !== null;
    }

    follow(now, modal) {
      if (now - this.#lookedAt < LOOK_EVERY_MS) return;
      this.#lookedAt = now;
      this.#video = videoCoveringTheScreen(modal);
      if (this.#video && !this.#video.muted) this.#heard.add(this.#video);
      const widgets = this.#isToBeWatched(this.#video) ? widgetsInSight(this.#isOutOfThePadsWay) : [];
      this.#isOpen = this.#isToBeWatched(this.#video) && !belongToAWebPage(widgets) && !isInFrontOf(this.#video, modal);
      this.#buttons = this.#isOpen ? widgets.filter(PlayerButtons.isOfUseWithAPad) : [];
      this.#noticeWhetherTheControlsAreGone(now);
      this.#noticeWhetherThePanelOpened(now);
      this.#panelOfTheSite = this.#controlsOpen ? this.#findThePanelOfTheSite() : null;
    }

    focusScope() {
      if (!this.#controlsOpen || this.#buttons.length === 0) return null;
      return this.#panel() ?? document.documentElement;
    }

    navigableIn(scope) {
      if (scope === this.#panelOfTheSite) return KasualPad.widgetsIn(scope);
      return this.#buttons.filter((button) => button.isConnected && KasualPad.containsAcrossShadows(scope, button));
    }

    primaryActionIn(scope) {
      const buttons = this.navigableIn(scope);
      if (this.#panel()) return buttons.find((button) => button.matches(PICKED)) ?? null;
      return PlayerButtons.playPauseAmong(buttons);
    }

    handle(intent) {
      const actions = this.#controlsOpen ? this.#controlsActions : this.#watchingActions;
      const movesTheFocus = this.#controlsOpen && (intent === Intent.SELECT || KasualPad.isDirection(intent));
      if (this.#controlsOpen) this.#wakeControls();
      actions[intent]?.();
      return !movesTheFocus;
    }

    noteActivated(button) {
      if (this.#panel() || PlayerButtons.playPauseAmong([button])) return;
      this.#panelOpener = { button, buttonsBefore: new Set(this.#buttons), pressedAt: performance.now() };
    }

    hints() {
      const canSkip = PlayerButtons.skipAmong(this.#buttons) !== null;
      if (!this.#controlsOpen) return canSkip ? PlayerHints.WATCHING_WITH_SKIP : PlayerHints.WATCHING;
      if (this.#panel()) return PlayerHints.PICKER;
      return canSkip ? PlayerHints.CONTROLS_WITH_SKIP : PlayerHints.CONTROLS;
    }

    describe() {
      if (!this.#isOpen) return this.#video ? "behind a page" : "none";
      const controls = this.#controlsOpen ? "requested" : "not requested";
      return `open, controls ${controls}, ${this.#buttons.length} buttons, panel ${KasualPad.describeElement(this.#panel())}`;
    }

    #isToBeWatched(video) {
      return video !== null && this.#heard.has(video);
    }

    #noticeWhetherTheControlsAreGone(now) {
      if (this.#buttons.length > 0) this.#controlsSeenAt = now;
      const gone = now - this.#controlsSeenAt >= CONTROLS_GIVE_UP_AFTER_MS;
      if (!this.#isOpen || gone) this.#forgetTheControls();
    }

    #noticeWhetherThePanelOpened(now) {
      const opener = this.#panelOpener;
      if (!opener || this.#panel()) return;
      if (now - opener.pressedAt >= PANEL_OPENS_WITHIN_MS) this.#panelOpener = null;
    }

    #panel() {
      if (this.#panelOfTheSite?.isConnected) return this.#panelOfTheSite;
      const opener = this.#panelOpener;
      if (!opener?.button.isConnected) return null;
      const appeared = this.#buttons.filter((button) => button.isConnected && !opener.buttonsBefore.has(button));
      return appeared.length > 0 ? KasualPad.closestAround(appeared) : null;
    }

    #openControls() {
      this.#controlsOpen = true;
      this.#controlsSeenAt = performance.now();
      this.#uncoverTheControls();
      this.#wakeControls();
    }

    #closeThePanelOrTheControls() {
      const hasAPanel = this.#panel() !== null;
      const opener = this.#panelOpener;
      this.#panelOpener = null;
      if (hasAPanel) this.#closeThePanelOpenedBy(opener?.button ?? null);
      else this.#forgetTheControls();
    }

    #forgetTheControls() {
      this.#controlsOpen = false;
      this.#panelOpener = null;
    }

    #wakeControls() {
      this.#pointerNudge = -this.#pointerNudge;
      KasualPad.movePointerAcross(this.#video, this.#pointerNudge);
    }

    #playOrPause() {
      if (this.#video.paused) this.#video.play().catch((error) => console.warn(`Not playing: ${error.message}`));
      else this.#video.pause();
      this.#wakeControls();
    }

    #seek(seconds) {
      const { currentTime, duration } = this.#video;
      this.#video.currentTime = within(0, currentTime + seconds, duration || Infinity);
      this.#wakeControls();
    }

    #changeVolume(step) {
      this.#video.volume = within(0, this.#video.volume + step, 1);
    }

    async #leave() {
      if (this.#isLeaving) return;
      this.#isLeaving = true;
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => {});
      else await this.#closeThePlayer();
      this.#isLeaving = false;
    }

    async #closeThePlayer() {
      if (this.#leavesTheWayOfTheSite()) return;
      this.#wakeControls();
      const button = await KasualPad.waitFor(
        () => PlayerButtons.leaveAmong(this.#buttons), LEAVE_BUTTON_SHOWS_WITHIN_MS);
      if (button) button.click();
      else if (isTheTopFrame) history.back();
      else browser.runtime.sendMessage({ cancelFromAFrame: true }).catch(() => {});
    }
  };
}
