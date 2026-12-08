import { KEYBOARD_LAYOUT } from "./keyboard-layout.js";

const windowsKeyNames = {
  Escape: ["Esc", "退出"],
  Backquote: ["Oem Tilde", "Oem 3"],
  PrintScreen: ["Print Screen", "PrtSc", "Prt Sc", "截图键", "打印屏幕"],
  Insert: ["Ins", "插入"],
  Delete: ["Del", "删除"],
  Backspace: ["Backspace", "Back Space", "Back", "退格"],
  Home: ["Home"],
  End: ["End"],
  Tab: ["Tab", "制表键", "制表符"],
  CapsLock: ["Caps Lock", "Caps", "大写锁定"],
  Enter: ["Enter", "Return", "回车"],
  PageUp: ["Page Up", "PgUp", "Previous", "上一页", "向上翻页"],
  PageDown: ["Page Down", "PgDn", "Next", "下一页", "向下翻页"],
  Minus: ["Oem Minus", "Oem 189"],
  Equal: ["Oem Plus", "Oem 187"],
  BracketLeft: ["Oem Open Brackets", "Oem 4"],
  BracketRight: ["Oem Close Brackets", "Oem 6"],
  Backslash: ["Oem Backslash", "Oem 5"],
  Semicolon: ["Oem 1"],
  Quote: ["Oem 7", "Oem Quotes"],
  Comma: ["Oem Comma"],
  Period: ["Oem Period"],
  Slash: ["Oem 2", "Oem Question"],
  ShiftLeft: ["Shift", "Left Shift"],
  ShiftRight: ["Right Shift"],
  ControlLeft: ["Ctrl", "Control", "Left Ctrl", "Left Control", "CtrlLeft"],
  ControlRight: ["Right Ctrl", "Right Control", "CtrlRight"],
  WinLeft: ["Left Windows", "Left Win", "Windows", "Win", "MetaLeft"],
  AltLeft: ["Alt", "Left Alt"],
  Space: ["Space", "Space Bar", "Spacebar", "空格"],
  ArrowUp: ["Up", "Up Arrow", "↑", "向上"],
  ArrowDown: ["Down", "Down Arrow", "↓", "向下"],
  ArrowLeft: ["Left", "Left Arrow", "←", "向左"],
  ArrowRight: ["Right", "Right Arrow", "→", "向右"],
};

function normalizeKeyName(name) {
  return name.normalize("NFKC").trim().replace(/\s+/g, " ").toLowerCase();
}

const keyIdByName = new Map();
for (const { id, label, shiftLabel } of KEYBOARD_LAYOUT) {
  const names = windowsKeyNames[id] ?? [label];
  keyIdByName.set(normalizeKeyName(id), id);
  for (const name of names) keyIdByName.set(normalizeKeyName(name), id);
  if (shiftLabel) keyIdByName.set(normalizeKeyName(label + shiftLabel), id);
}

export function mapKeyCounts(recordedCounts) {
  const counts = new Map();
  let other = 0;
  for (const [name, count] of Object.entries(recordedCounts)) {
    const id = keyIdByName.get(normalizeKeyName(name));
    if (id) counts.set(id, (counts.get(id) ?? 0) + count);
    else other += count;
  }
  return { counts, other };
}

export function newKeyPresses(snapshot, previous) {
  if (snapshot.reset || !previous) return {};
  if (snapshot.source !== "python") return snapshot.presses;
  if (previous.source !== "python" || snapshot.cursor !== previous.cursor) return {};

  const presses = Object.create(null);
  for (const [day, counts] of Object.entries(snapshot.daily)) {
    for (const [name, count] of Object.entries(counts)) {
      const increase = count - (previous.daily[day]?.[name] ?? 0);
      if (increase > 0) presses[name] = (presses[name] ?? 0) + increase;
    }
  }
  return presses;
}

export function createPressQueue() {
  return { pending: 0, startedAt: null, duration: 0 };
}

export function syncKeyTotal(queue, total, additions) {
  queue.pending = Math.min(total, queue.pending + additions);
  return total - queue.pending;
}

export function advanceKeyPress(queue, time) {
  if (queue.startedAt !== null && time - queue.startedAt >= queue.duration) {
    queue.startedAt = null;
  }

  const started = queue.startedAt === null && queue.pending > 0;
  if (started) {
    queue.duration = Math.max(80, 220 - (queue.pending - 1) * 18);
    queue.pending -= 1;
    queue.startedAt = time;
  }

  const progress = queue.startedAt === null ? 0 : (time - queue.startedAt) / queue.duration;
  return { started, depth: Math.sin(progress * Math.PI) };
}
