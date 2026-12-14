KasualPad.navigateWithThePad = (createSite) => {
  if (KasualPad.navigatesWithThePad) return;
  KasualPad.navigatesWithThePad = true;
  const site = createSite();
  KasualPad.ignoreStrayPointerHover();

  const feedback = new KasualPad.SoundFeedback();
  const focus = new KasualPad.SpatialFocus(site, feedback);
  const keyboard = new KasualPad.OnScreenKeyboard(feedback, (input) => site.commitText(input));
  const controller = new KasualPad.PadController(site, focus, keyboard, feedback);
  const hintBar = new KasualPad.HintBar();
  const kasualDesktopPad = new KasualPad.KasualDesktopPad();
  new KasualPad.KasualDesktopLink({
    onChange: (kasualDesktop) => {
      KasualPad.BottomChrome.keepTheHintBarAboveTheBottomBy(kasualDesktop.hintBarMargin);
      kasualDesktopPad.followKasualDesktop(kasualDesktop);
    },
    onPadFrame: (frame) => kasualDesktopPad.follow(frame),
  }).start();
  const diagnostics = new KasualPad.PadDiagnostics(() => [
    ...focus.diagnostics(),
    ...site.diagnostics(focus.current),
  ]);

  const stickScroll = new KasualPad.StickScroll((pixels) => controller.scrollBy(pixels));

  let keysInHand = false;
  const handle = (intent) => {
    if (!site.ownsThePad()) return;
    hintBar.wake();
    controller.handle(intent);
  };
  const handlePad = (intent) => {
    keysInHand = false;
    handle(intent);
  };
  const noticeTheKeys = () => {
    if (keysInHand || !site.ownsThePad()) return;
    keysInHand = true;
    browser.runtime.sendMessage({ keysUsed: true }).catch(() => {});
  };

  new KasualPad.KeySource({
    onIntent: handle,
    onScreenKeyboard: keyboard,
    offers: (button) => KasualPad.Hints.offers(controller.hints(), button),
    onKeysUsed: noticeTheKeys,
  }).start();
  new KasualPad.GamepadSource(
    handlePad,
    (pads, now) => {
      diagnostics.show(pads);
      if (!site.ownsThePad()) {
        hintBar.letGo();
        site.yieldThePad();
        return;
      }
      controller.tick(now);
      stickScroll.follow(pads, now);
      hintBar.show(controller.hints(), now);
    },
    kasualDesktopPad.readPads,
  ).start();
};
