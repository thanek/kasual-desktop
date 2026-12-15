{
  const { Intent, Hints } = KasualPad;

  const SELECT = Hints.action("A", "select");
  const PLAY_PAUSE = Hints.action("A", "playPause");
  const SKIP = Hints.action("Y", "skip");
  const EXIT_PLAYER = Hints.action("B", "exitPlayer");
  const HIDE_CONTROLS = Hints.action("B", "hideControls");

  const watching = (actions) => Hints.screen({
    directions: [Intent.LEFT, Intent.RIGHT],
    navLabel: "seek",
    adjust: [Intent.UP, Intent.DOWN],
    adjustLabel: "controls",
    bumpers: Hints.pair(["LB", "RB"], "seekLong"),
    triggers: Hints.VOLUME,
    actions,
    autoHide: true,
  });

  const controls = (actions) => Hints.screen({
    directions: Hints.ALL_WAYS,
    triggers: Hints.VOLUME,
    actions,
  });

  KasualPad.PlayerHints = Object.freeze({
    WATCHING: watching([PLAY_PAUSE, EXIT_PLAYER]),
    WATCHING_WITH_SKIP: watching([PLAY_PAUSE, SKIP, EXIT_PLAYER]),
    CONTROLS: controls([SELECT, HIDE_CONTROLS]),
    CONTROLS_WITH_SKIP: controls([SELECT, SKIP, HIDE_CONTROLS]),
    PICKER: Hints.screen({
      directions: Hints.ALL_WAYS,
      actions: [SELECT, Hints.action("B", "close")],
    }),
  });
}
