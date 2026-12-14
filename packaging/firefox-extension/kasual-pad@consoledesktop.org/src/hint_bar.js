{
  const AUTO_HIDE_AFTER_MS = 4000;

  const translated = (key) => browser.i18n.getMessage(key) || key;
  const forKasualDesktop = ({ button, label }) => ({
    button: button.toLowerCase(),
    label: translated(label),
    key: KasualPad.keyCapOf(button),
  });

  const asKitHints = (hints) => ({
    directions: hints.directions,
    nav_label: translated(hints.navLabel),
    adjust: hints.adjust,
    adjust_label: translated(hints.adjustLabel),
    bumpers: hints.bumpers.map(forKasualDesktop),
    triggers: hints.triggers.map(forKasualDesktop),
    overlay: hints.overlay && forKasualDesktop(hints.overlay),
    actions: hints.actions.map(forKasualDesktop),
  });

  KasualPad.HintBar = class {
    #shown = null;
    #sent;
    #lastActivityAt = 0;

    wake(now = performance.now()) {
      this.#lastActivityAt = now;
    }

    letGo() {
      this.#shown = null;
      this.#sent = undefined;
    }

    show(hints, now) {
      if (hints !== this.#shown) {
        this.#shown = hints;
        this.wake(now);
      }
      const dozing = hints.autoHide && now - this.#lastActivityAt > AUTO_HIDE_AFTER_MS;
      const wanted = dozing ? null : hints;
      if (wanted === this.#sent) return;
      this.#sent = wanted;
      browser.runtime.sendMessage({ hints: wanted && asKitHints(wanted) }).catch(() => {});
    }
  };
}
