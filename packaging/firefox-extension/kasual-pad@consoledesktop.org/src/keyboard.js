{
  const KEYS = {
    " ": { code: "Space", keyCode: 32 },
    Escape: { code: "Escape", keyCode: 27 },
    Enter: { code: "Enter", keyCode: 13 },
    m: { code: "KeyM", keyCode: 77 },
    ArrowLeft: { code: "ArrowLeft", keyCode: 37 },
    ArrowUp: { code: "ArrowUp", keyCode: 38 },
    ArrowRight: { code: "ArrowRight", keyCode: 39 },
    ArrowDown: { code: "ArrowDown", keyCode: 40 },
  };

  KasualPad.pressKey = (key, target = document.activeElement ?? document.body) => {
    const { code, keyCode } = KEYS[key];
    for (const type of ["keydown", "keyup"]) {
      target.dispatchEvent(new KeyboardEvent(type, {
        key, code, keyCode, bubbles: true, cancelable: true, composed: true,
      }));
    }
  };
}
