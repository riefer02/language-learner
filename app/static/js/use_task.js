// Sentence-frame "Use it" tasks: one tap sends an answer to the server,
// which grades it and records first-attempt evidence when appropriate.
(function () {
  "use strict";

  const csrf =
    (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  const stateApi = window.KikuUseTaskState || {};
  const tasks = Array.prototype.slice.call(
    document.querySelectorAll("[data-use-task]")
  );
  if (!tasks.length) return;

  function setFeedback(task, message, visible) {
    const feedback = task.querySelector("[data-use-feedback]");
    if (!feedback) return;
    if (!visible) {
      feedback.textContent = "";
      feedback.hidden = true;
      return;
    }
    feedback.hidden = false;
    feedback.textContent = message;
  }

  function focusFeedback(task) {
    const feedback = task.querySelector("[data-use-feedback]");
    if (feedback) feedback.focus();
  }

  function lockTiles(task, solved) {
    const buttons = Array.prototype.slice.call(
      task.querySelectorAll(".construct-tile")
    );
    buttons.forEach(function (button) {
      button.disabled = Boolean(solved);
      button.classList.toggle("is-locked", Boolean(solved));
    });
  }

  function setBusy(task, busy) {
    task.dataset.busy = busy ? "1" : "0";
    const buttons = Array.prototype.slice.call(
      task.querySelectorAll(".construct-tile")
    );
    buttons.forEach(function (button) {
      if (busy) {
        button.setAttribute("aria-busy", "true");
      } else {
        button.removeAttribute("aria-busy");
      }
    });
  }

  function markTile(task, text, className) {
    const buttons = Array.prototype.slice.call(
      task.querySelectorAll(".construct-tile")
    );
    buttons.forEach(function (button) {
      if (button.dataset.tile === text) {
        button.classList.add(className);
      }
    });
  }

  function resultMessage(stage, data) {
    if (typeof stateApi.resultMessage === "function") {
      return stateApi.resultMessage(stage, data);
    }
    return data.correct
      ? "Correct."
      : data.message || "Not quite. Try another word.";
  }

  function updateUseCount() {
    const line = document.querySelector("[data-use-count]");
    if (!line) return;
    const total = line.dataset.useTotal || "0";
    const built = document.querySelectorAll(
      ".construct-use-task.is-solved"
    ).length;
    line.textContent = built + " / " + total + " sentence tasks built";
  }

  function applyResult(task, button, data, answerText) {
    const slot = task.querySelector("[data-use-slot]");
    const stage = task.dataset.stage || "learn";
    if (data.correct) {
      const answer = data.answer || answerText || button.dataset.tile || "";
      if (slot) {
        slot.textContent = answer;
        slot.classList.add("is-built");
      }
      markTile(task, answer, "is-correct");
      task.classList.add("is-solved");
      setBusy(task, false);
      setFeedback(task, resultMessage(stage, data), true);
      focusFeedback(task);
      lockTiles(task, true);
      if (stage === "learn") {
        updateUseCount();
        const line = document.querySelector("[data-evidence-line]");
        if (line && line.dataset.baselineState === "not-started") {
          line.dataset.baselineState = "started";
          line.textContent =
            "Use baseline saved. 7-day check-in: coming due; " +
            "30-day check-in: coming due.";
        }
      }
      return;
    }

    if (stage === "learn") {
      markTile(task, button.dataset.tile || "", "is-wrong");
      setBusy(task, false);
      setFeedback(task, resultMessage(stage, data), true);
      return;
    }

    // A delayed check-in records the first attempt whether it passes or not.
    const answer = data.answer || "";
    markTile(task, button.dataset.tile || "", "is-wrong");
    if (slot && answer) {
      slot.textContent = answer;
      slot.classList.add("is-built", "is-revealed");
    }
    markTile(task, answer, "is-correct");
    task.classList.add("is-solved");
    setBusy(task, false);
    setFeedback(task, resultMessage(stage, data), true);
    focusFeedback(task);
    lockTiles(task, true);
  }

  tasks.forEach(function (task) {
    const buttons = Array.prototype.slice.call(
      task.querySelectorAll(".construct-tile")
    );
    buttons.forEach(function (button) {
      button.addEventListener("click", async function () {
        if (task.dataset.busy === "1" || task.classList.contains("is-solved")) {
          return;
        }
        buttons.forEach(function (candidate) {
          candidate.classList.remove("is-wrong");
        });
        setBusy(task, true);
        setFeedback(task, "", false);
        try {
          const response = await fetch(task.dataset.answerUrl, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrf,
            },
            body: JSON.stringify({
              task_id: task.dataset.taskId,
              stage: task.dataset.stage || "learn",
              answer: button.dataset.tile || "",
            }),
          });
          const data = await response.json().catch(function () {
            return {};
          });
          if (!response.ok) {
            const error = new Error(
              data.error || "Could not check that answer."
            );
            error.status = response.status;
            throw error;
          }
          applyResult(task, button, data, button.dataset.tile || "");
        } catch (error) {
          if (
            error.status === 409 &&
            (task.dataset.stage || "learn") !== "learn"
          ) {
            task.classList.add("is-solved");
            setBusy(task, false);
            setFeedback(
              task,
              "This check-in was already recorded. Reload the page to see it.",
              true
            );
            focusFeedback(task);
            lockTiles(task, true);
            return;
          }
          setBusy(task, false);
          setFeedback(
            task,
            error.message || "Could not check that answer.",
            true
          );
        }
      });
    });
  });
})();
