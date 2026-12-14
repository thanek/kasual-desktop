{
  const { Intent } = KasualPad;

  const action = (button, label) => Object.freeze({ button, label });
  const pair = (buttons, label) => Object.freeze(buttons.map((button) => action(button, label)));
  const screen = ({
    directions = [], navLabel = "navigate", adjust = [], adjustLabel = "adjust",
    bumpers = [], triggers = [], overlay = null, actions = [], autoHide = false,
  }) => Object.freeze({ directions, navLabel, adjust, adjustLabel, bumpers, triggers, overlay, actions, autoHide });
  const offers = ({ actions, bumpers, triggers }, button) =>
    [...actions, ...bumpers, ...triggers].some((hint) => hint.button === button);

  KasualPad.Hints = Object.freeze({
    action,
    pair,
    screen,
    offers,
    ALL_WAYS: Object.freeze([Intent.LEFT, Intent.RIGHT, Intent.UP, Intent.DOWN]),
    VOLUME: pair(["LT", "RT"], "volume"),
    HOME_MENU: action("home", "showHideMenu"),
  });
}
