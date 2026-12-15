KasualPad.navigateWithThePad = (createPage) => {
  if (KasualPad.navigatesWithThePad) return;
  KasualPad.navigatesWithThePad = true;
  KasualPad.ignoreStrayPointerHover();

  const feedback = new KasualPad.SoundFeedback();
  const addressToast = new KasualPad.AddressToast();
  const page = createPage(addressToast);
  const shell = new KasualPad.KioskShell({ page, feedback, addressToast });
  const focus = new KasualPad.SpatialFocus(page, feedback);
  const keyboard = new KasualPad.OnScreenKeyboard(feedback, (input) => shell.commitText(input));
  const optionList = new KasualPad.OptionList(feedback);
  const controller = new KasualPad.PadController({ page, shell, focus, keyboard, optionList, feedback });
  const hintBar = new KasualPad.HintBar();
  const kasualDesktopPad = new KasualPad.KasualDesktopPad();
  new KasualPad.KasualDesktopLink({
    onChange: (kasualDesktop) => {
      KasualPad.BottomChrome.keepTheHintBarAboveTheBottomBy(kasualDesktop.hintBarMargin);
      kasualDesktopPad.followKasualDesktop(kasualDesktop);
      shell.followKasualDesktop(kasualDesktop);
    },
    onPadFrame: (frame) => kasualDesktopPad.follow(frame),
    onHoldConfirmed: () => kasualDesktopPad.confirmTheHold(),
  }).start();
  const diagnostics = new KasualPad.PadDiagnostics(() => [
    ...focus.diagnostics(),
    ...page.diagnostics(focus.current),
  ]);

  const stickScroll = new KasualPad.StickScroll((pixels) => controller.scrollBy(pixels));

  const ownsThePad = () => page.ownsThePad({ evenOverAFrame: shell.isAsking });

  let keysInHand = false;
  const handle = (intent) => {
    if (!ownsThePad()) return;
    hintBar.wake();
    controller.handle(intent);
  };
  const handlePad = (intent) => {
    keysInHand = false;
    handle(intent);
  };
  const passDown = (intent) => {
    const frame = page.frameHoldingThePad?.();
    if (!frame) return;
    const frameId = browser.runtime.getFrameId(frame);
    browser.runtime.sendMessage({ keyIntentForAFrame: intent, frameId }).catch(() => {});
  };
  const handleKey = (intent, { fromAbove = false } = {}) => {
    if (ownsThePad()) handle(intent);
    else if (fromAbove || window === top) passDown(intent);
    else browser.runtime.sendMessage({ keyIntentFromAFrame: intent }).catch(() => {});
  };
  const isIntent = (value) => Object.values(KasualPad.Intent).includes(value);
  browser.runtime.onMessage.addListener(({ keyIntentFromAFrame, keyIntentFromAbove }, sender) => {
    if (sender.tab !== undefined) return;
    if (window === top && isIntent(keyIntentFromAFrame)) handleKey(keyIntentFromAFrame);
    else if (isIntent(keyIntentFromAbove)) handleKey(keyIntentFromAbove, { fromAbove: true });
  });
  const noticeTheKeys = () => {
    if (keysInHand) return;
    keysInHand = true;
    browser.runtime.sendMessage({ keysUsed: true }).catch(() => {});
  };

  new KasualPad.KeySource({
    onIntent: handleKey,
    onScreenKeyboard: keyboard,
    offers: (button) => KasualPad.Hints.offers(controller.hints(), button),
    onKeysUsed: noticeTheKeys,
  }).start();
  new KasualPad.GamepadSource(
    handlePad,
    (pads, now) => {
      diagnostics.show(pads);
      shell.tick();
      if (!ownsThePad()) {
        hintBar.letGo();
        page.yieldThePad();
        return;
      }
      controller.tick(now);
      stickScroll.follow(pads, now);
      hintBar.show(controller.hints(), now);
    },
    kasualDesktopPad.readPads,
  ).start();
};
