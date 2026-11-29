{
  const MARGIN_WITHOUT_KASUAL_DESKTOP_PX = 32;
  const GAP_ABOVE_THE_HINT_BAR_PX = 16;

  let hintBarMargin = MARGIN_WITHOUT_KASUAL_DESKTOP_PX;

  KasualPad.BottomChrome = Object.freeze({
    keepTheHintBarAboveTheBottomBy(margin) {
      if (Number.isFinite(margin)) hintBarMargin = margin;
    },

    hintBarBottom: () => hintBarMargin,

    aboveTheHintBar: () => hintBarMargin + KasualPad.Kit.hintBar.height + GAP_ABOVE_THE_HINT_BAR_PX,
  });
}
