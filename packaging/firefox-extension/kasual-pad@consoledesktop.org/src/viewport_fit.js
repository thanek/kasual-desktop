{
  const UNZOOMED = 1;
  const ZOOM_ROUNDING_TOLERANCE = 0.05;
  const FITTED_ATTRIBUTE = "data-kasual-pad-fitted";

  let fitOutcome = "not requested";
  let pageZoom = UNZOOMED;
  let layoutWidth = null;

  const describeReply = ({ zoom, error }) => (error ? `failed: ${error}` : `zoom ${zoom.toFixed(3)}`);

  const pageHasTakenTheZoom = ({ zoom, unzoomedWidth }) =>
    Math.abs((innerWidth * zoom) / unzoomedWidth - 1) <= ZOOM_ROUNDING_TOLERANCE;

  const uncoverThePage = () => document.documentElement.setAttribute(FITTED_ATTRIBUTE, "");
  const coverThePageOnNextFullscreen = () => document.documentElement.removeAttribute(FITTED_ATTRIBUTE);

  const requestFit = async () => {
    const fullscreen = KasualPad.isTvMode();
    const reply = await browser.runtime.sendMessage({
      fitViewport: { targetWidth: layoutWidth, fullscreen },
    }).catch((error) => ({ error: `no reply: ${error.message}` }));
    pageZoom = reply.zoom ?? UNZOOMED;
    fitOutcome = `${fullscreen ? "fullscreen" : "windowed"}, ${describeReply(reply)}`;
    if (!fullscreen) coverThePageOnNextFullscreen();
    else if (reply.error || pageHasTakenTheZoom(reply)) uncoverThePage();
  };

  KasualPad.fitViewportToLayoutWidth = (width) => {
    const firstFit = layoutWidth === null;
    layoutWidth = width;
    requestFit();
    if (firstFit) addEventListener("resize", requestFit);
  };

  KasualPad.viewportFitOutcome = () => fitOutcome;
  KasualPad.pageZoom = () => pageZoom;
}
