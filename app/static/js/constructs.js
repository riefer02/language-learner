// Construct lessons: one generated multiple-choice question at a time.
(function () {
  "use strict";

  const root = document.getElementById("construct-lesson");
  const dataEl = document.getElementById("construct-data");
  if (!root || !dataEl) return;

  let payload;
  try {
    payload = JSON.parse(dataEl.textContent || "{}");
  } catch (error) {
    return;
  }

  const exercises = Array.isArray(payload.exercises)
    ? payload.exercises
    : [];
  const language = payload.language || root.dataset.language || "";
  const targetKinds = { transform: true, identify: true };

  const kindEl = document.getElementById("construct-kind");
  const promptEl = document.getElementById("construct-prompt");
  const optionsEl = document.getElementById("construct-options");
  const feedbackEl = document.getElementById("construct-feedback");
  const nextBtn = document.getElementById("construct-next");
  const progressBar = document.getElementById("construct-bar");
  const progressLabel = document.getElementById("construct-progress-label");

  const state = {
    index: 0,
    solved: 0,
    correct: false,
    complete: false,
  };

  function clearChildren(parent) {
    while (parent && parent.firstChild) {
      parent.removeChild(parent.firstChild);
    }
  }

  function updateProgress() {
    if (progressBar) progressBar.value = state.solved;
    if (progressLabel) {
      progressLabel.textContent =
        state.solved + " / " + exercises.length + " done";
    }
  }

  function setFeedback(message, hidden) {
    if (!feedbackEl) return;
    if (hidden) {
      feedbackEl.textContent = "";
      feedbackEl.hidden = true;
      return;
    }
    feedbackEl.hidden = false;
    feedbackEl.textContent = message;
  }

  function renderOption(option, exercise) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "drill-option construct-option";
    button.dataset.value = option.value;

    const label = document.createElement("span");
    label.className = "construct-option-label";
    label.textContent = option.label || option.value;
    if (targetKinds[exercise.kind]) {
      label.setAttribute("lang", language);
    }
    button.appendChild(label);

    if (option.detail) {
      const detail = document.createElement("span");
      detail.className = "construct-option-detail";
      detail.textContent = option.detail;
      button.appendChild(detail);
    }
    button.addEventListener("click", function () {
      choose(button, option.value);
    });
    return button;
  }

  function choose(button, value) {
    if (state.correct || state.complete) return;
    const exercise = exercises[state.index];
    if (!exercise || !optionsEl) return;
    const optionButtons = Array.prototype.slice.call(
      optionsEl.querySelectorAll(".construct-option")
    );
    optionButtons.forEach(function (candidate) {
      candidate.classList.remove("incorrect");
    });

    if (value === exercise.answer) {
      state.correct = true;
      state.solved += 1;
      updateProgress();
      optionButtons.forEach(function (candidate) {
        candidate.disabled = true;
        if (candidate.dataset.value === exercise.answer) {
          candidate.classList.add("correct");
        }
      });
      setFeedback("Correct. " + exercise.explanation, false);
      if (nextBtn) {
        nextBtn.disabled = false;
        nextBtn.focus();
      }
      return;
    }

    button.classList.add("incorrect");
    setFeedback("Not quite. Try again.", false);
  }

  function renderExercise(focusPrompt) {
    const exercise = exercises[state.index];
    if (!exercise) {
      renderComplete();
      return;
    }
    state.correct = false;
    if (kindEl) kindEl.textContent = exercise.kind_label || "Practice";
    if (promptEl) promptEl.textContent = exercise.prompt;
    if (optionsEl) {
      clearChildren(optionsEl);
      exercise.options.forEach(function (option) {
        optionsEl.appendChild(renderOption(option, exercise));
      });
    }
    setFeedback("", true);
    if (nextBtn) {
      nextBtn.disabled = true;
      nextBtn.textContent =
        state.index === exercises.length - 1
          ? "Finish lesson"
          : "Next question";
    }
    if (focusPrompt && promptEl) {
      promptEl.focus();
    }
  }

  function renderComplete() {
    state.complete = true;
    state.correct = false;
    if (kindEl) kindEl.textContent = "Lesson complete";
    if (promptEl) {
      promptEl.textContent =
        "You finished all " + exercises.length + " questions.";
    }
    clearChildren(optionsEl);
    setFeedback("Lesson complete.", false);
    if (nextBtn) {
      nextBtn.disabled = false;
      nextBtn.textContent = "Practice again";
    }
    updateProgress();
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", function () {
      if (state.complete) {
        state.complete = false;
        state.index = 0;
        state.solved = 0;
        updateProgress();
        renderExercise(true);
        return;
      }
      if (!state.correct) return;
      state.index += 1;
      if (state.index >= exercises.length) {
        renderComplete();
      } else {
        renderExercise(true);
      }
    });
  }

  if (!exercises.length) {
    if (kindEl) kindEl.textContent = "Practice";
    if (promptEl) promptEl.textContent = "No questions for this lesson yet.";
    if (nextBtn) nextBtn.disabled = true;
    updateProgress();
    return;
  }

  updateProgress();
  renderExercise();
})();
