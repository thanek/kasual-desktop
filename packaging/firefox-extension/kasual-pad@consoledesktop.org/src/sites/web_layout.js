{
  const WEB_LAYOUT_WIDTH_PX = 1440;
  const WIDEST_LAYOUT_WIDTH_PX = 2160;
  const OVERFLOW_TOLERANCE_PX = 1;
  const ZOOM_LEVELS = [0.5, 0.67, 0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
  const UNZOOMED = ZOOM_LEVELS.indexOf(1);
  const STORED_UNDER = "zoomOfTheSite";

  let fittedWidth = WEB_LAYOUT_WIDTH_PX;
  let zoomLevel = UNZOOMED;

  const site = () => location.host || location.origin;

  const fit = () => KasualPad.fitViewportToLayoutWidth(Math.round(fittedWidth / ZOOM_LEVELS[zoomLevel]));

  const widenToTheContent = () => {
    if (zoomLevel !== UNZOOMED) return;
    const contentWidth = document.documentElement.scrollWidth;
    if (contentWidth > innerWidth + OVERFLOW_TOLERANCE_PX) {
      fittedWidth = Math.min(contentWidth, WIDEST_LAYOUT_WIDTH_PX);
      fit();
    }
  };

  const storedZooms = async () => (await browser.storage.local.get(STORED_UNDER))[STORED_UNDER] ?? {};

  const rememberTheZoom = async () => {
    const zooms = await storedZooms();
    if (zoomLevel === UNZOOMED) delete zooms[site()];
    else zooms[site()] = ZOOM_LEVELS[zoomLevel];
    await browser.storage.local.set({ [STORED_UNDER]: zooms });
  };

  const levelOf = (zoom) => Math.max(0, ZOOM_LEVELS.indexOf(zoom));

  const startWithTheRememberedZoom = async () => {
    const remembered = (await storedZooms().catch(() => ({})))[site()];
    zoomLevel = remembered === undefined ? UNZOOMED : levelOf(remembered);
    fit();
  };

  KasualPad.zoomThePage = (step) => {
    const next = Math.min(Math.max(zoomLevel + step, 0), ZOOM_LEVELS.length - 1);
    if (next === zoomLevel) return null;
    zoomLevel = next;
    fittedWidth = WEB_LAYOUT_WIDTH_PX;
    fit();
    widenToTheContent();
    rememberTheZoom().catch((error) => console.warn(`Zoom not remembered: ${error.message}`));
    return Math.round(ZOOM_LEVELS[zoomLevel] * 100);
  };

  if (window === top) {
    startWithTheRememberedZoom();
    addEventListener("load", widenToTheContent);
    addEventListener("resize", () => requestAnimationFrame(widenToTheContent));
  }
}
