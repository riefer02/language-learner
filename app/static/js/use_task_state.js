// Pure result-message decisions for the one-tap "Use it" tasks.
(function (root) {
  "use strict";

  function resultMessage(stage, data) {
    const extra = [data.sentence, data.translation, data.explanation]
      .filter(function (part) {
        return Boolean(part);
      })
      .join(" ");
    if (data.correct) {
      const prefix =
        stage === "learn"
          ? "Correct. Use baseline saved."
          : "Correct. Recorded as passed.";
      return [prefix, extra]
        .filter(function (part) {
          return Boolean(part);
        })
        .join(" ");
    }
    if (stage === "learn") {
      return data.message || "Not quite. Try another word.";
    }
    return ["Recorded — not yet.", extra]
      .filter(function (part) {
        return Boolean(part);
      })
      .join(" ");
  }

  const api = { resultMessage };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.KikuUseTaskState = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
