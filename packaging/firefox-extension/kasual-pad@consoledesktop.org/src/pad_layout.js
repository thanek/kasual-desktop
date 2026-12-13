{
  const { Intent } = KasualPad;

  const PRESS_THRESHOLD = 0.5;
  const STICK_DEAD_ZONE = 0.2;
  const TRIGGER_AXIS_PRESSED_ABOVE = 0;
  const TRIGGER_AXIS_AT_REST = -1;

  const STANDARD_BUTTON_AS_FIREFOX_REPORTS_IT_ON_LINUX = Object.freeze({
    SOUTH: 0,
    EAST: 1,
    NORTH: 2,
    WEST: 3,
    TL: 4,
    TR: 5,
    TL2: 6,
    TR2: 7,
    SELECT: 8,
    START: 9,
    THUMBL: 10,
    THUMBR: 11,
    DPAD_UP: 12,
    DPAD_DOWN: 13,
    DPAD_LEFT: 14,
    DPAD_RIGHT: 15,
  });
  const STANDARD_AXIS = Object.freeze({ LEFT_X: 0, LEFT_Y: 1, RIGHT_X: 2, RIGHT_Y: 3 });

  const Button = STANDARD_BUTTON_AS_FIREFOX_REPORTS_IT_ON_LINUX;

  const STANDARD_LAYOUT_AS_FIREFOX_REPORTS_IT_ON_LINUX = {
    buttons: [
      [Button.SOUTH, Intent.SELECT],
      [Button.EAST, Intent.CANCEL],
      [Button.NORTH, Intent.ACTIONS],
      [Button.WEST, Intent.CLOSE],
      [Button.TL, Intent.SECTION_PREV],
      [Button.TR, Intent.SECTION_NEXT],
      [Button.TL2, Intent.VOLUME_DOWN],
      [Button.TR2, Intent.VOLUME_UP],
      [Button.START, Intent.MENU],
      [Button.DPAD_UP, Intent.UP],
      [Button.DPAD_DOWN, Intent.DOWN],
      [Button.DPAD_LEFT, Intent.LEFT],
      [Button.DPAD_RIGHT, Intent.RIGHT],
    ],
    triggerAxes: [],
    directionAxes: [{ x: STANDARD_AXIS.LEFT_X, y: STANDARD_AXIS.LEFT_Y }],
    caretAxes: { x: STANDARD_AXIS.RIGHT_X, y: STANDARD_AXIS.RIGHT_Y },
    scrollAxis: STANDARD_AXIS.RIGHT_Y,
    zoomModifier: Button.THUMBL,
  };

  const UNMAPPED_EVDEV_LAYOUT = {
    buttons: [
      [0, Intent.SELECT],
      [1, Intent.CANCEL],
      [2, Intent.ACTIONS],
      [3, Intent.CLOSE],
      [4, Intent.SECTION_PREV],
      [5, Intent.SECTION_NEXT],
      [7, Intent.MENU],
    ],
    triggerAxes: [
      [2, Intent.VOLUME_DOWN],
      [5, Intent.VOLUME_UP],
    ],
    directionAxes: [{ x: 0, y: 1 }, { x: 6, y: 7 }],
    caretAxes: { x: 3, y: 4 },
    scrollAxis: 4,
    zoomModifier: 9,
  };

  const isPressed = (pad, index) => {
    const button = pad.buttons[index];
    return button?.pressed === true || (button?.value ?? 0) >= PRESS_THRESHOLD;
  };

  const isTriggerPulled = (pad, index) => (pad.axes[index] ?? TRIGGER_AXIS_AT_REST) > TRIGGER_AXIS_PRESSED_ABOVE;

  const DIRECTIONS = { left: Intent.LEFT, right: Intent.RIGHT, up: Intent.UP, down: Intent.DOWN };
  const CARET_STEPS = { left: Intent.CARET_LEFT, right: Intent.CARET_RIGHT, up: Intent.CARET_UP, down: Intent.CARET_DOWN };
  const ZOOM_STEPS = { left: Intent.ZOOM_OUT, right: Intent.ZOOM_IN, up: Intent.ZOOM_IN, down: Intent.ZOOM_OUT };

  const addAxisIntents = (active, pad, axes, intents) => {
    const x = pad.axes[axes.x] ?? 0;
    const y = pad.axes[axes.y] ?? 0;
    if (x <= -PRESS_THRESHOLD) active.add(intents.left);
    if (x >= PRESS_THRESHOLD) active.add(intents.right);
    if (y <= -PRESS_THRESHOLD) active.add(intents.up);
    if (y >= PRESS_THRESHOLD) active.add(intents.down);
  };

  const layoutOf = (pad) =>
    (pad.mapping === "standard" ? STANDARD_LAYOUT_AS_FIREFOX_REPORTS_IT_ON_LINUX : UNMAPPED_EVDEV_LAYOUT);

  const zoomsWithTheRightStick = (pad) => isPressed(pad, layoutOf(pad).zoomModifier);

  const scrollTiltOf = (pad) => {
    if (zoomsWithTheRightStick(pad)) return 0;
    const tilt = pad.axes[layoutOf(pad).scrollAxis] ?? 0;
    return Math.abs(tilt) > STICK_DEAD_ZONE ? tilt : 0;
  };

  KasualPad.STANDARD_BUTTON = STANDARD_BUTTON_AS_FIREFOX_REPORTS_IT_ON_LINUX;
  KasualPad.STANDARD_AXIS = STANDARD_AXIS;

  KasualPad.scrollTilt = (pads) =>
    pads.map(scrollTiltOf).reduce((strongest, tilt) => (Math.abs(tilt) > Math.abs(strongest) ? tilt : strongest), 0);

  KasualPad.activeIntents = (pad) => {
    const layout = layoutOf(pad);
    const active = new Set();
    for (const [index, intent] of layout.buttons) {
      if (isPressed(pad, index)) active.add(intent);
    }
    for (const [index, intent] of layout.triggerAxes) {
      if (isTriggerPulled(pad, index)) active.add(intent);
    }
    for (const axes of layout.directionAxes) addAxisIntents(active, pad, axes, DIRECTIONS);
    addAxisIntents(active, pad, layout.caretAxes, zoomsWithTheRightStick(pad) ? ZOOM_STEPS : CARET_STEPS);
    return active;
  };
}
