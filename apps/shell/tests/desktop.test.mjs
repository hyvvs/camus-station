import test from "node:test";
import assert from "node:assert/strict";
import {
  matchShortcut,
  normalizeAppearance,
  readPlan,
} from "../lib/desktop.mjs";

test("desktop shortcuts respect platform, modifiers and ordinary typing", () => {
  const event = {
    key: "P",
    ctrlKey: true,
    metaKey: false,
    shiftKey: true,
    altKey: false,
  };
  assert.equal(matchShortcut(event, "Mod+Shift+p"), true);
  assert.equal(matchShortcut(event, "Mod+p"), false);
  assert.equal(
    matchShortcut({ ...event, ctrlKey: false }, "Mod+Shift+p"),
    false,
  );
  assert.equal(
    matchShortcut(
      { ...event, ctrlKey: false, metaKey: true },
      "Mod+Shift+p",
      true,
    ),
    true,
  );
  assert.equal(
    matchShortcut({ ...event, metaKey: true }, "Mod+Shift+p", true),
    false,
  );
});
test("corrupt appearance preferences cannot produce invalid CSS values", () => {
  assert.deepEqual(
    normalizeAppearance({
      theme: "<script>",
      blur: Infinity,
      opacity: -4,
      brightness: 999,
      backgroundBlur: "50px",
      reducedTransparency: "true",
    }),
    {
      theme: "graphite",
      opacity: 35,
      blur: 12,
      brightness: 180,
      backgroundBlur: 0,
      reducedTransparency: false,
    },
  );
});
test("invalid or duplicate locally stored tasks are ignored", () => {
  const row = {
    id: "task1",
    text: "Review integration rules",
    createdAt: 1,
    completedAt: null,
  };
  assert.deepEqual(
    readPlan([
      row,
      row,
      null,
      { ...row, id: "task2", completedAt: "yesterday" },
    ]),
    [row],
  );
  assert.deepEqual(readPlan({ tasks: [row] }), []);
});
