import test from "node:test";
import assert from "node:assert/strict";
import {
  advanceKeyPress,
  createPressQueue,
  mapKeyCounts,
  newKeyPresses,
  syncKeyTotal,
} from "../src/key-activity.js";

test("maps XAssistant names to the reference layout and keeps unknown keys", () => {
  const result = mapKeyCounts({
    Shift: 3,
    "Right Shift": 2,
    "8": 4,
    Spacebar: 5,
    "Unknown (scan 0x63, vk 0x07)": 6,
  });

  assert.equal(result.counts.get("ShiftLeft"), 3);
  assert.equal(result.counts.get("ShiftRight"), 2);
  assert.equal(result.counts.get("Digit8"), 4);
  assert.equal(result.counts.get("Space"), 5);
  assert.equal(result.other, 6);
});

test("queues each newly observed count for a visible key press", () => {
  const queue = createPressQueue();
  assert.equal(syncKeyTotal(queue, 3, 3), 0);
  assert.equal(queue.pending, 3);

  const first = advanceKeyPress(queue, 0);
  assert.equal(first.started, true);
  assert.equal(queue.pending, 2);
  assert.ok(advanceKeyPress(queue, 110).depth > 0.9);

  const second = advanceKeyPress(queue, 220);
  assert.equal(second.started, true);
  assert.equal(queue.pending, 1);
  assert.equal(syncKeyTotal(queue, 3, 0), 2);
});

test("counts only new Python presses across midnight even if the three-month total decreases", () => {
  const previous = {
    source: "python",
    cursor: "session",
    counts: { Space: 30 },
    daily: { "2026-11-21": { Space: 7 }, "2026-11-22": { Space: 8, ControlRight: 1 } },
  };
  const snapshot = {
    source: "python",
    cursor: "session",
    counts: { Space: 20, ControlRight: 2 },
    daily: { "2026-11-22": { Space: 9, ControlRight: 1 }, "2026-11-23": { Space: 2, ControlRight: 1 } },
  };
  assert.deepEqual(mapKeyCounts(newKeyPresses(snapshot, previous)).counts, new Map([
    ["Space", 3], ["ControlRight", 1],
  ]));
  assert.deepEqual(Object.entries(newKeyPresses(snapshot, snapshot)), []);
  assert.deepEqual(newKeyPresses(snapshot, null), {});
  assert.deepEqual(newKeyPresses({ ...snapshot, reset: true }, previous), {});
});
