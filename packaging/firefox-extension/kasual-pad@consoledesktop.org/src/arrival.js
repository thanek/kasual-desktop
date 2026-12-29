{
  const SETTLES_WITHIN_MS = 3000;
  const PLACES_LEFT_KEY = "kasualPadPlacesLeft";

  const placesLeftInThisTab = () => new Map(JSON.parse(sessionStorage.getItem(PLACES_LEFT_KEY) ?? "[]"));
  const keepForThisTab = (places) => sessionStorage.setItem(PLACES_LEFT_KEY, JSON.stringify([...places]));

  const wasLoadedByGoingBack = () => performance.getEntriesByType("navigation").at(0)?.type === "back_forward";

  const linksTo = (pathname) =>
    Array.from(document.querySelectorAll("a[href]")).filter((link) => link.pathname === pathname);

  const placeOf = (link) => ({ pathname: link.pathname, position: linksTo(link.pathname).indexOf(link) });

  const linkAt = ({ pathname, position }) => {
    const links = linksTo(pathname);
    return links[position] ?? links.at(-1) ?? null;
  };

  const isSamePlace = (one, other) => one?.pathname === other?.pathname && one?.position === other?.position;

  const bringIntoItsRow = (link) => {
    if (!KasualPad.isReachable(link)) link.scrollIntoView({ inline: "nearest", block: "nearest", behavior: "instant" });
  };

  KasualPad.Arrival = class {
    #entry;
    #currentPage;
    #page = null;
    #pageBefore = null;
    #settlesAt = -Infinity;
    #isReturning = wasLoadedByGoingBack();
    #placesLeft = placesLeftInThisTab();

    constructor(entry, currentPage) {
      this.#entry = entry;
      this.#currentPage = currentPage;
    }

    expectAReturn() {
      this.#isReturning = true;
    }

    settle() {
      this.#settlesAt = -Infinity;
    }

    follow(now, focus) {
      const page = this.#currentPage();
      if (page !== this.#page) this.#arriveAt(page, now);
      if (now < this.#settlesAt) this.#holdTheFocus(focus);
      else this.#rememberThePlaceOf(focus.current);
    }

    #arriveAt(page, now) {
      const bouncedOffTheNextPage = page === this.#pageBefore && now < this.#settlesAt;
      this.#pageBefore = this.#page;
      this.#page = page;
      this.#settlesAt = now + SETTLES_WITHIN_MS;
      if (!this.#isReturning && !bouncedOffTheNextPage) this.#leave(page, null);
      this.#isReturning = false;
    }

    #holdTheFocus(focus) {
      const placeLeft = this.#placesLeft.get(this.#page);
      const linkLeft = placeLeft ? linkAt(placeLeft) : null;
      if (linkLeft) bringIntoItsRow(linkLeft);
      const target = linkLeft ?? this.#entry();
      if (target && target !== focus.current) focus.focusOn(target);
    }

    #rememberThePlaceOf(element) {
      if (element) this.#leave(this.#page, element.matches("a[href]") ? placeOf(element) : null);
    }

    #leave(page, place) {
      if (isSamePlace(this.#placesLeft.get(page), place)) return;
      if (place) this.#placesLeft.set(page, place);
      else this.#placesLeft.delete(page);
      keepForThisTab(this.#placesLeft);
    }
  };
}
