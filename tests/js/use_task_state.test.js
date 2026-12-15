const test = require("node:test");
const assert = require("node:assert/strict");

const { resultMessage } = require("../../app/static/js/use_task_state.js");

test("learn correct announces the sentence and baseline", () => {
  const message = resultMessage("learn", {
    correct: true,
    sentence: "ምንም አላየሁም",
    translation: "I saw nothing.",
    explanation: "With a negative verb, ምንም means “nothing.”",
  });

  assert.match(message, /^Correct\. Use baseline saved\./);
  assert.match(message, /ምንም አላየሁም/);
  assert.match(message, /I saw nothing\./);
});

test("learn wrong returns the retry message", () => {
  assert.equal(
    resultMessage("learn", { correct: false }),
    "Not quite. Try another word."
  );
  assert.equal(
    resultMessage("learn", { correct: false, message: "Try again." }),
    "Try again."
  );
});

test("check-in correct records a pass with the full sentence", () => {
  const message = resultMessage("day7", {
    correct: true,
    sentence: "ምንም አልፈልግም",
    translation: "I don’t want anything.",
    explanation: "With a negative verb.",
  });

  assert.match(message, /^Correct\. Recorded as passed\./);
  assert.match(message, /ምንም አልፈልግም/);
});

test("check-in wrong records the result and reveals the sentence", () => {
  const message = resultMessage("day30", {
    correct: false,
    answer: "ማንም",
    sentence: "ማንም አላየሁም",
    translation: "I saw no one.",
    explanation: "ማንም + a negative verb means “no one.”",
  });

  assert.match(message, /^Recorded — not yet\./);
  assert.match(message, /ማንም አላየሁም/);
  assert.match(message, /I saw no one\./);
});
