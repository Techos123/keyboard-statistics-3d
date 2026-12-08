const UNIT_GAP = 0.13;
const ROW_DEPTH = 1.08;
const SHIFT_LABELS = {
  Backquote: "~",
  Digit1: "!",
  Digit2: "@",
  Digit3: "#",
  Digit4: "$",
  Digit5: "%",
  Digit6: "^",
  Digit7: "&",
  Digit8: "*",
  Digit9: "(",
  Digit0: ")",
  Minus: "_",
  Equal: "+",
  BracketLeft: "{",
  BracketRight: "}",
  Backslash: "|",
  Semicolon: ":",
  Quote: "\"",
  Comma: "<",
  Period: ">",
  Slash: "?",
};

function key(id, label, width = 1, gapBefore = UNIT_GAP) {
  return { id, label, width, gapBefore };
}

function row(keys) {
  keys[0].gapBefore = 0;
  return keys;
}

const rows = [
  row([
    key("Escape", "Esc"),
    key("F1", "F1", 1, 0.42),
    key("F2", "F2"),
    key("F3", "F3"),
    key("F4", "F4"),
    key("F5", "F5"),
    key("F6", "F6"),
    key("F7", "F7"),
    key("F8", "F8"),
    key("F9", "F9"),
    key("F10", "F10"),
    key("F11", "F11"),
    key("F12", "F12"),
    key("PrintScreen", "PrtSc", 1, 0.42),
    key("Insert", "Ins"),
    key("Delete", "Del"),
  ]),
  row([
    key("Backquote", String.fromCharCode(96)),
    ..."1234567890".split("").map((digit) => key("Digit" + digit, digit)),
    key("Minus", "-"),
    key("Equal", "="),
    key("Backspace", "Back", 2),
    key("Home", "Home"),
  ]),
  row([
    key("Tab", "Tab", 1.5),
    ..."QWERTYUIOP".split("").map((letter) => key("Key" + letter, letter)),
    key("BracketLeft", "["),
    key("BracketRight", "]"),
    key("Backslash", String.fromCharCode(92), 1.5),
    key("End", "End"),
  ]),
  row([
    key("CapsLock", "Caps", 1.75),
    ..."ASDFGHJKL".split("").map((letter) => key("Key" + letter, letter)),
    key("Semicolon", ";"),
    key("Quote", "'"),
    key("Enter", "Enter", 2.25),
    key("PageUp", "PgUp"),
  ]),
  row([
    key("ShiftLeft", "Shift", 2.25),
    ..."ZXCVBNM".split("").map((letter) => key("Key" + letter, letter)),
    key("Comma", ","),
    key("Period", "."),
    key("Slash", "/"),
    key("ShiftRight", "Shift", 2.25),
    key("ArrowUp", "↑"),
    key("PageDown", "PgDn"),
  ]),
  row([
    key("ControlLeft", "Ctrl", 1.5),
    key("WinLeft", "Win", 1.25),
    key("AltLeft", "Alt", 1.25),
    key("Space", "Space", 6.25),
    key("Fn", "Fn", 1.25),
    key("ControlRight", "Ctrl", 1.25),
    key("ArrowLeft", "←"),
    key("ArrowDown", "↓"),
    key("ArrowRight", "→"),
  ]),
];

export const KEYBOARD_LAYOUT = rows.flatMap((keys, rowIndex) => {
  const rowWidth = keys.reduce((total, current) => total + current.width + current.gapBefore, 0);
  let cursor = -rowWidth / 2;

  return keys.map((current) => {
    cursor += current.gapBefore;
    const positionedKey = {
      ...current,
      shiftLabel: SHIFT_LABELS[current.id] ?? "",
      x: cursor + current.width / 2,
      z: (rowIndex - (rows.length - 1) / 2) * ROW_DEPTH,
      row: rowIndex,
    };
    cursor += current.width;
    return positionedKey;
  });
});
