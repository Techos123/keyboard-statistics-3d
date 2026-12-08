import test from "node:test";
import assert from "node:assert/strict";
import { KEYBOARD_LAYOUT } from "../src/keyboard-layout.js";

test("keyboard layout contains all 83 keys from the reference image", () => {
  assert.equal(KEYBOARD_LAYOUT.length, 83);
  assert.equal(new Set(KEYBOARD_LAYOUT.map((key) => key.id)).size, 83);
});

test("key sizes and modifiers match the compact reference layout", () => {
  const byId = new Map(KEYBOARD_LAYOUT.map((key) => [key.id, key]));

  assert.equal(byId.get("Backspace").width, 2);
  assert.equal(byId.get("Tab").width, 1.5);
  assert.equal(byId.get("Enter").width, 2.25);
  assert.equal(byId.get("ShiftLeft").width, 2.25);
  assert.equal(byId.get("ShiftRight").width, 2.25);
  assert.equal(byId.get("Space").width, 6.25);
  assert.notEqual(byId.get("ControlLeft").id, byId.get("ControlRight").id);
  assert.equal(byId.get("Digit8").label + byId.get("Digit8").shiftLabel, "8*");
  assert.equal(byId.get("Slash").label + byId.get("Slash").shiftLabel, "/?");
  assert.equal(byId.get("Period").label + byId.get("Period").shiftLabel, ".>");
});
