{
  const SAYS = {
    PLAY_PAUSE: /play[-_ ]?pause|\b(play|pause|resume)\b|odtw[oó]rz|wstrzymaj|pauz|wzn[oó]w/i,
    LEAVE: /\b(close|exit|back|leave)\b|zamknij|wyjd[zź]|wstecz|wr[oó][cć]|powr[oó]t/i,
    SKIP: /\bskip|\bnext\b|pomi[nń]|nast[eę]pn/i,
    REWIND: /skip[-_ ]?(back|forward)|rewind|przewi/i,
    NEXT_PAGE: /\b(next|previous) page|(nast[eę]pna|poprzednia) strona/i,
    SECONDS: /\d+ ?s\b|\bsec|sekund/i,
    OF_NO_USE_ON_A_TV: /full[-_ ]?screen|pe[lł]n\w* ekran|picture[-_ ]in[-_ ]picture|obraz w obrazie/i,
  };

  const LABELLING_ATTRIBUTES = ["id", "aria-label", "title", "data-testid", "data-automation-id"];
  const READABLE_CLASS = /^[a-z][a-z_-]*$/i;

  const whatItSays = (element) => [
    ...LABELLING_ATTRIBUTES.map((name) => element.getAttribute(name) ?? ""),
    ...Array.from(element.classList).filter((name) => READABLE_CLASS.test(name)),
    element.textContent.trim(),
  ].join(" ");

  const saying = (pattern) => (element) => pattern.test(whatItSays(element));
  const isSlider = (element) => element.matches('input[type="range"], [role="slider"]');

  const sayingBut = (pattern, ...exceptions) => (element) =>
    saying(pattern)(element) && !exceptions.some((exception) => saying(exception)(element));

  KasualPad.PlayerButtons = Object.freeze({
    playPauseAmong: (buttons) => buttons.find(saying(SAYS.PLAY_PAUSE)) ?? null,
    leaveAmong: (buttons) => buttons.find(sayingBut(SAYS.LEAVE, SAYS.REWIND, SAYS.SECONDS)) ?? null,
    skipAmong: (buttons) => buttons.find(sayingBut(SAYS.SKIP, SAYS.REWIND, SAYS.NEXT_PAGE)) ?? null,
    isOfUseWithAPad: (element) => !isSlider(element) && !saying(SAYS.OF_NO_USE_ON_A_TV)(element),
  });
}
