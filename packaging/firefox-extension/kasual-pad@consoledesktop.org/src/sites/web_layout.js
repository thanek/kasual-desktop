{
  const WEB_LAYOUT_WIDTH_PX = 960;
  const WIDEST_LAYOUT_WIDTH_PX = 1440;
  const OVERFLOW_TOLERANCE_PX = 1;

  const widenToTheContent = () => {
    const contentWidth = document.documentElement.scrollWidth;
    if (contentWidth > innerWidth + OVERFLOW_TOLERANCE_PX) {
      KasualPad.fitViewportToLayoutWidth(Math.min(contentWidth, WIDEST_LAYOUT_WIDTH_PX));
    }
  };

  if (window === top) {
    KasualPad.fitViewportToLayoutWidth(WEB_LAYOUT_WIDTH_PX);
    addEventListener("load", widenToTheContent);
    addEventListener("resize", () => requestAnimationFrame(widenToTheContent));
  }
}
