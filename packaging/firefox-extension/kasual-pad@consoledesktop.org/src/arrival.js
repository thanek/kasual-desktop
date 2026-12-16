{
  const SETTLES_WITHIN_MS = 3000;

  const linksTo = (pathname) =>
    Array.from(document.querySelectorAll("a[href]")).filter((link) => link.pathname === pathname);

  const placeOf = (link) => ({ pathname: link.pathname, position: linksTo(link.pathname).indexOf(link) });

  const linkAt = ({ pathname, position }) => linksTo(pathname)[position] ?? null;

  KasualPad.Arrival = class {
    #entry;
    #page = null;
    #settlesAt = -Infinity;
    #isReturning = false;
    #placesLeft = new Map();

    constructor(entry) {
      this.#entry = entry;
    }

    expectAReturn() {
      this.#isReturning = true;
    }

    settle() {
      this.#settlesAt = -Infinity;
    }

    follow(now, focus) {
      if (location.pathname !== this.#page) this.#arriveAt(location.pathname, now);
      if (now < this.#settlesAt) this.#holdTheFocus(focus);
      else this.#rememberThePlaceOf(focus.current);
    }

    #arriveAt(page, now) {
      this.#page = page;
      this.#settlesAt = now + SETTLES_WITHIN_MS;
      if (!this.#isReturning) this.#placesLeft.delete(page);
      this.#isReturning = false;
    }

    #holdTheFocus(focus) {
      const placeLeft = this.#placesLeft.get(this.#page);
      const target = (placeLeft && linkAt(placeLeft)) ?? this.#entry();
      if (target && target !== focus.current) focus.focusOn(target);
    }

    #rememberThePlaceOf(element) {
      if (element?.matches("a[href]")) this.#placesLeft.set(this.#page, placeOf(element));
      else if (element) this.#placesLeft.delete(this.#page);
    }
  };
}
