// Pattern grid: tap cells to build words, or practice finding them.
// State is per page (plus solved words in localStorage); no network calls.
(function () {
  "use strict";

  const root = document.getElementById("pattern-root");
  const dataEl = document.getElementById("pattern-data");
  if (!root || !dataEl) return;

  let payload;
  try {
    payload = JSON.parse(dataEl.textContent || "{}");
  } catch (error) {
    return;
  }

  const grid = payload.grid || {};
  const rows = grid.rows || [];
  const columns = grid.columns || [];
  const cells = grid.cells || [];
  const words = grid.words || [];
  const language = payload.language || root.dataset.language || "";
  const gridSlug = grid.slug || root.dataset.grid || "";
  const storageKey = "kiku-pattern-" + language + "-" + gridSlug;

  const rowKeys = rows.map(function (row) {
    return row.key;
  });
  const columnKeys = columns.map(function (column) {
    return column.key;
  });
  const rowByKey = {};
  rows.forEach(function (row) {
    rowByKey[row.key] = row;
  });
  const columnByKey = {};
  columns.forEach(function (column) {
    columnByKey[column.key] = column;
  });

  const cellByPos = {};
  cells.forEach(function (cell) {
    cellByPos[cell.row + "\u0000" + cell.column] = cell;
  });

  function cellAt(rowKey, columnKey) {
    return cellByPos[rowKey + "\u0000" + columnKey] || null;
  }

  const table = document.getElementById("pattern-table");
  const cellButtons = Array.prototype.slice.call(
    document.querySelectorAll(".pattern-cell")
  );
  const buttonByPos = {};
  const buttonsByRow = {};
  const buttonsByColumn = {};
  cellButtons.forEach(function (button) {
    const row = button.dataset.row;
    const column = button.dataset.column;
    buttonByPos[row + "\u0000" + column] = button;
    if (!buttonsByRow[row]) buttonsByRow[row] = [];
    if (!buttonsByColumn[column]) buttonsByColumn[column] = [];
    buttonsByRow[row].push(button);
    buttonsByColumn[column].push(button);
  });
  const rowHeads = {};
  document.querySelectorAll("[data-row-head]").forEach(function (head) {
    rowHeads[head.dataset.rowHead] = head;
  });
  const colHeads = {};
  document.querySelectorAll("[data-col-head]").forEach(function (head) {
    colHeads[head.dataset.colHead] = head;
  });

  const modeButtons = Array.prototype.slice.call(
    document.querySelectorAll("[data-pattern-mode]")
  );
  const panelExplore = document.querySelector(
    '[data-pattern-panel="explore"]'
  );
  const panelPractice = document.querySelector(
    '[data-pattern-panel="practice"]'
  );
  const readout = document.getElementById("pattern-readout");
  const undoBtn = document.getElementById("pattern-undo");
  const clearBtn = document.getElementById("pattern-clear");
  const statusEl = document.getElementById("pattern-status");
  const targetEl = document.getElementById("pattern-target");
  const targetTranslitEl = document.getElementById("pattern-target-translit");
  const targetGlossEl = document.getElementById("pattern-target-gloss");
  const practiceProgressEl = document.getElementById("pattern-practice-progress");
  const hintBtn = document.getElementById("pattern-hint-btn");
  const skipBtn = document.getElementById("pattern-skip-btn");
  const nextBtn = document.getElementById("pattern-next-btn");
  const wordProgressEl = document.getElementById("pattern-word-progress");
  const audio = document.getElementById("pattern-audio");
  const wordButtons = Array.prototype.slice.call(
    document.querySelectorAll(".pattern-word")
  );

  const reduceMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let activeTabStop = null;
  let crossedCells = [];
  let crossedHeads = [];
  let activeAudioButton = null;
  const timers = [];

  const state = {
    mode: "explore",
    selected: [],
    practice: {
      index: 0,
      position: 0,
      solved: loadSolved(),
    },
  };

  function later(callback, delay) {
    const id = window.setTimeout(function () {
      const index = timers.indexOf(id);
      if (index !== -1) timers.splice(index, 1);
      callback();
    }, delay);
    timers.push(id);
    return id;
  }

  function clearTimers() {
    timers.forEach(function (id) {
      window.clearTimeout(id);
    });
    timers.length = 0;
  }

  function setStatus(message) {
    if (!statusEl) return;
    statusEl.textContent = message;
  }

  function loadSolved() {
    const solved = new Set();
    try {
      const raw = window.localStorage.getItem(storageKey);
      if (!raw) return solved;
      const saved = JSON.parse(raw);
      if (!Array.isArray(saved)) return solved;
      const known = new Set(
        words.map(function (word) {
          return word.text;
        })
      );
      saved.forEach(function (text) {
        if (known.has(text)) solved.add(text);
      });
    } catch (error) {
      return solved;
    }
    return solved;
  }

  function saveSolved() {
    try {
      window.localStorage.setItem(
        storageKey,
        JSON.stringify(Array.from(state.practice.solved))
      );
    } catch (error) {
      // Private mode or storage full: practice still works for this page.
    }
  }

  function solvedCount() {
    let count = 0;
    words.forEach(function (word) {
      if (state.practice.solved.has(word.text)) count += 1;
    });
    return count;
  }

  function updateWordProgress() {
    if (!wordProgressEl) return;
    if (!words.length) {
      wordProgressEl.textContent = "No words in this grid";
      return;
    }
    wordProgressEl.textContent =
      solvedCount() + " of " + words.length + " built";
  }

  function renderWordSolvedStates() {
    wordButtons.forEach(function (button) {
      const index = Number(button.dataset.wordIndex);
      const word = words[index];
      if (!word) return;
      const solved = state.practice.solved.has(word.text);
      button.classList.toggle("is-solved", solved);
      button.setAttribute(
        "aria-label",
        word.gloss +
          ": " +
          word.text +
          " (" +
          word.transliteration +
          ")" +
          (solved ? " — built" : "")
      );
    });
  }

  function clearSelectedClasses() {
    cellButtons.forEach(function (button) {
      button.classList.remove("is-selected");
    });
  }

  function clearPracticeClasses() {
    cellButtons.forEach(function (button) {
      button.classList.remove("is-practice-ok", "is-wrong", "is-hint");
    });
    clearCross();
  }

  function hasCellState(button) {
    return (
      button.classList.contains("is-selected") ||
      button.classList.contains("is-practice-ok") ||
      button.classList.contains("is-wrong") ||
      button.classList.contains("is-hint")
    );
  }

  function clearCross() {
    crossedCells.forEach(function (button) {
      button.classList.remove("is-cross", "is-row-cross", "is-col-cross");
    });
    crossedCells = [];
    crossedHeads.forEach(function (head) {
      head.classList.remove("is-cross-head");
    });
    crossedHeads = [];
  }

  function markCross(button, rowCross, colCross) {
    if (hasCellState(button)) return;
    button.classList.add("is-cross");
    if (rowCross) button.classList.add("is-row-cross");
    if (colCross) button.classList.add("is-col-cross");
    if (crossedCells.indexOf(button) === -1) crossedCells.push(button);
  }

  function setCross(button) {
    clearCross();
    const row = button.dataset.row;
    const column = button.dataset.column;
    if (rowHeads[row]) {
      rowHeads[row].classList.add("is-cross-head");
      crossedHeads.push(rowHeads[row]);
    }
    if (colHeads[column]) {
      colHeads[column].classList.add("is-cross-head");
      crossedHeads.push(colHeads[column]);
    }
    (buttonsByRow[row] || []).forEach(function (candidate) {
      markCross(candidate, true, false);
    });
    (buttonsByColumn[column] || []).forEach(function (candidate) {
      markCross(candidate, false, true);
    });
  }

  function setTabStop(button, shouldFocus) {
    if (!button) return;
    if (activeTabStop && activeTabStop !== button) {
      activeTabStop.tabIndex = -1;
    }
    activeTabStop = button;
    button.tabIndex = 0;
    if (shouldFocus) button.focus();
  }

  function clearReadout() {
    if (!readout) return;
    while (readout.firstChild) readout.removeChild(readout.firstChild);
  }

  function appendText(parent, tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    parent.appendChild(node);
    return node;
  }

  function renderExplore() {
    clearSelectedClasses();
    state.selected.forEach(function (cell) {
      const button = buttonByPos[cell.row + "\u0000" + cell.column];
      if (button) button.classList.add("is-selected");
    });
    if (undoBtn) undoBtn.disabled = state.selected.length === 0;
    if (clearBtn) clearBtn.disabled = state.selected.length === 0;
    if (!readout) return;

    clearReadout();
    if (!state.selected.length) {
      appendText(
        readout,
        "p",
        "learn-meta",
        "Tap a cell in the grid to start building a word."
      );
      wordButtons.forEach(function (button) {
        button.classList.remove("is-current");
      });
      return;
    }

    const strip = appendText(readout, "div", "pattern-strip");
    let combinedText = "";
    let combinedTranslit = "";
    state.selected.forEach(function (cell, index) {
      combinedText += cell.text;
      combinedTranslit += cell.transliteration || "";
      if (index > 0) {
        appendText(strip, "span", "pattern-operator", "+");
      }
      const tile = appendText(strip, "span", "pattern-tile");
      const glyph = appendText(
        tile,
        "span",
        "pattern-tile-glyph",
        cell.text
      );
      glyph.setAttribute("lang", language);
      appendText(
        tile,
        "span",
        "pattern-tile-translit",
        cell.transliteration || ""
      );
    });
    appendText(strip, "span", "pattern-operator", "=");
    const result = appendText(strip, "span", "pattern-result");
    const resultGlyph = appendText(
      result,
      "span",
      "pattern-result-glyph",
      combinedText
    );
    resultGlyph.setAttribute("lang", language);

    const matched = words.find(function (word) {
      return word.text === combinedText;
    });
    wordButtons.forEach(function (button) {
      const index = Number(button.dataset.wordIndex);
      button.classList.toggle(
        "is-current",
        Boolean(matched && words[index] && words[index].text === matched.text)
      );
    });
    if (matched) {
      strip.classList.add("is-match");
      const meaning =
        matched.transliteration + " · " + matched.gloss +
        (matched.note ? " · " + matched.note : "");
      appendText(readout, "p", "pattern-readout-meaning", meaning);
    } else {
      appendText(
        readout,
        "p",
        "pattern-readout-meaning",
        combinedTranslit || "—"
      );
    }
  }

  function clearPracticeCellClasses() {
    cellButtons.forEach(function (button) {
      button.classList.remove(
        "is-practice-ok",
        "is-wrong",
        "is-hint"
      );
    });
  }

  function firstUnsolvedIndex() {
    for (let index = 0; index < words.length; index += 1) {
      if (!state.practice.solved.has(words[index].text)) return index;
    }
    return -1;
  }

  function nextUnsolvedIndexAfter(currentIndex) {
    if (!words.length) return -1;
    for (let offset = 1; offset <= words.length; offset += 1) {
      const index = (currentIndex + offset) % words.length;
      if (!state.practice.solved.has(words[index].text)) return index;
    }
    return -1;
  }

  function renderPracticeProgress() {
    if (!practiceProgressEl) return;
    const word = words[state.practice.index];
    if (!words.length) {
      practiceProgressEl.textContent = "No words in this grid.";
      return;
    }
    if (!word || state.practice.index < 0) {
      practiceProgressEl.textContent =
        "You built all " + words.length + " words.";
      return;
    }
    practiceProgressEl.textContent =
      "Word " +
      (state.practice.index + 1) +
      " of " +
      words.length +
      " · " +
      state.practice.position +
      " / " +
      word.cells.length +
      " cells";
  }

  function startPractice(index) {
    clearTimers();
    clearPracticeCellClasses();
    state.practice.index = index;
    state.practice.position = 0;

    if (!words.length) {
      if (targetEl) targetEl.textContent = "—";
      if (targetTranslitEl) targetTranslitEl.textContent = "";
      if (targetGlossEl) targetGlossEl.textContent = "No words in this grid";
      if (hintBtn) hintBtn.disabled = true;
      if (skipBtn) skipBtn.disabled = true;
      if (nextBtn) {
        nextBtn.disabled = true;
        nextBtn.textContent = "Next word";
      }
      renderPracticeProgress();
      return;
    }

    const word = words[index];
    if (!word) {
      if (targetEl) {
        targetEl.textContent = "✓";
        targetEl.setAttribute("lang", language);
      }
      if (targetTranslitEl) targetTranslitEl.textContent = "";
      if (targetGlossEl) targetGlossEl.textContent = "All words built";
      if (hintBtn) hintBtn.disabled = true;
      if (skipBtn) skipBtn.disabled = true;
      if (nextBtn) {
        nextBtn.disabled = false;
        nextBtn.textContent = "Start over";
        nextBtn.dataset.action = "restart";
      }
      renderPracticeProgress();
      setStatus("All words built. Start over to practice them again.");
      return;
    }

    if (targetEl) {
      targetEl.textContent = word.text;
      targetEl.setAttribute("lang", language);
    }
    if (targetTranslitEl) targetTranslitEl.textContent = word.transliteration;
    if (targetGlossEl) targetGlossEl.textContent = word.gloss;
    if (hintBtn) hintBtn.disabled = false;
    if (skipBtn) skipBtn.disabled = false;
    if (nextBtn) {
      nextBtn.disabled = true;
      nextBtn.textContent = "Next word";
      delete nextBtn.dataset.action;
    }
    renderPracticeProgress();
    setStatus("Build " + word.text + ". Tap its cells in order.");
  }

  function setMode(mode) {
    if (mode !== "practice") mode = "explore";
    if (mode === "practice" && !words.length) return;
    clearTimers();
    state.mode = mode;
    root.dataset.mode = mode;
    modeButtons.forEach(function (button) {
      const active = button.dataset.patternMode === mode;
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
    if (panelExplore) panelExplore.hidden = mode !== "explore";
    if (panelPractice) panelPractice.hidden = mode !== "practice";
    clearCross();
    clearPracticeCellClasses();
    if (mode === "explore") {
      renderExplore();
      setStatus("Explore mode. Tap cells to build a word.");
    } else {
      clearSelectedClasses();
      startPractice(firstUnsolvedIndex());
    }
  }

  function handleCellClick(button) {
    setTabStop(button, false);
    const cell = {
      row: button.dataset.row,
      column: button.dataset.column,
      text: button.dataset.text,
      transliteration: button.dataset.transliteration || "",
    };

    if (state.mode === "explore") {
      if (state.selected.length >= 12) {
        setStatus("Clear the strip before adding more cells.");
        return;
      }
      state.selected.push(cell);
      renderExplore();
      const combined = state.selected
        .map(function (item) {
          return item.text;
        })
        .join("");
      const translit = state.selected
        .map(function (item) {
          return item.transliteration;
        })
        .join("");
      const matched = words.find(function (word) {
        return word.text === combined;
      });
      if (matched) {
        setStatus(
          matched.text +
            " — " +
            matched.transliteration +
            " — " +
            matched.gloss +
            ". Built from " +
            state.selected
              .map(function (item) {
                return item.text;
              })
              .join(" + ") +
            "."
        );
      } else {
        setStatus("Selected " + combined + ". " + translit + ".");
      }
      return;
    }

    const word = words[state.practice.index];
    if (!word) return;
    const expected = word.cells[state.practice.position];
    if (!expected) return;
    if (cell.row === expected[0] && cell.column === expected[1]) {
      button.classList.remove("is-wrong");
      button.classList.add("is-practice-ok");
      state.practice.position += 1;
      renderPracticeProgress();
      if (state.practice.position >= word.cells.length) {
        state.practice.solved.add(word.text);
        saveSolved();
        renderWordSolvedStates();
        updateWordProgress();
        if (hintBtn) hintBtn.disabled = true;
        if (skipBtn) skipBtn.disabled = true;
        if (nextBtn) {
          nextBtn.disabled = false;
          nextBtn.textContent = "Next word";
          delete nextBtn.dataset.action;
        }
        setStatus(
          "Yes — " +
            word.text +
            " (" +
            word.transliteration +
            "). " +
            word.gloss +
            ". Built!"
        );
      } else {
        setStatus(
          "Yes — " +
            cell.text +
            " (" +
            cell.transliteration +
            "). Keep going."
        );
      }
    } else {
      button.classList.remove("is-hint");
      button.classList.add("is-wrong");
      later(function () {
        button.classList.remove("is-wrong");
      }, 700);
      setStatus(
        "That cell is " +
          cell.text +
          " (" +
          cell.transliteration +
          "). Try again."
      );
    }
  }

  function handleWordClick(button) {
    const index = Number(button.dataset.wordIndex);
    const word = words[index];
    if (!word) return;
    if (state.mode !== "explore") setMode("explore");
    state.selected = word.cells
      .map(function (pair) {
        const cell = cellAt(pair[0], pair[1]);
        if (!cell) return null;
        return {
          row: cell.row,
          column: cell.column,
          text: cell.text,
          transliteration: cell.transliteration,
        };
      })
      .filter(Boolean);
    renderExplore();
    setStatus(
      word.text +
        " — " +
        word.transliteration +
        " — " +
        word.gloss +
        ". Built from " +
        word.cells
          .map(function (pair) {
            const cell = cellAt(pair[0], pair[1]);
            return cell ? cell.text : "";
          })
          .join(" + ") +
        "."
    );
    if (table) {
      const box = table.getBoundingClientRect();
      if (box.top < 0 || box.bottom > window.innerHeight) {
        table.scrollIntoView({
          behavior: reduceMotion ? "auto" : "smooth",
          block: "start",
        });
      }
    }
  }

  function handleHint() {
    const word = words[state.practice.index];
    if (!word) return;
    const expected = word.cells[state.practice.position];
    if (!expected) return;
    const button = buttonByPos[expected[0] + "\u0000" + expected[1]];
    const cell = cellAt(expected[0], expected[1]);
    if (!button || !cell) return;
    button.classList.add("is-hint");
    later(function () {
      button.classList.remove("is-hint");
    }, 1800);
    const row = rowByKey[cell.row];
    const column = columnByKey[cell.column];
    setStatus(
      "Hint: " +
        cell.text +
        " (" +
        cell.transliteration +
        ") — row " +
        (row ? row.detail || row.label : cell.row) +
        ", column " +
        (column ? column.detail || column.label : cell.column) +
        "."
    );
  }

  function handleAdvance(fromSkip) {
    if (!words.length) return;
    if (!fromSkip && nextBtn && nextBtn.dataset.action === "restart") {
      state.practice.solved.clear();
      saveSolved();
      renderWordSolvedStates();
      updateWordProgress();
      startPractice(0);
      return;
    }
    if (fromSkip) {
      startPractice((state.practice.index + 1) % words.length);
      return;
    }
    const nextIndex = nextUnsolvedIndexAfter(state.practice.index);
    if (nextIndex === -1) {
      startPractice(-1);
      return;
    }
    startPractice(nextIndex);
  }

  function clearExplore() {
    state.selected = [];
    renderExplore();
  }

  modeButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      if (button.dataset.patternMode === state.mode) return;
      setMode(button.dataset.patternMode);
    });
  });

  if (table) {
    table.addEventListener("click", function (event) {
      const button = event.target.closest(".pattern-cell");
      if (button) handleCellClick(button);
    });
    table.addEventListener("pointerover", function (event) {
      const button = event.target.closest(".pattern-cell");
      if (button) setCross(button);
    });
    table.addEventListener("pointerleave", clearCross);
    table.addEventListener("focusin", function (event) {
      const button = event.target.closest(".pattern-cell");
      if (button) setCross(button);
    });
    table.addEventListener("focusout", clearCross);
    table.addEventListener("keydown", function (event) {
      const button = event.target.closest(".pattern-cell");
      if (!button) return;
      const rowIndex = rowKeys.indexOf(button.dataset.row);
      const colIndex = columnKeys.indexOf(button.dataset.column);
      if (rowIndex === -1 || colIndex === -1) return;
      let nextRow = rowIndex;
      let nextCol = colIndex;
      if (event.key === "ArrowUp") nextRow = Math.max(0, rowIndex - 1);
      else if (event.key === "ArrowDown") {
        nextRow = Math.min(rowKeys.length - 1, rowIndex + 1);
      } else if (event.key === "ArrowLeft") {
        nextCol = Math.max(0, colIndex - 1);
      } else if (event.key === "ArrowRight") {
        nextCol = Math.min(columnKeys.length - 1, colIndex + 1);
      } else if (event.key === "Home") {
        nextCol = 0;
      } else if (event.key === "End") {
        nextCol = columnKeys.length - 1;
      } else {
        return;
      }
      event.preventDefault();
      const nextButton =
        buttonByPos[rowKeys[nextRow] + "\u0000" + columnKeys[nextCol]];
      if (nextButton) setTabStop(nextButton, true);
    });
  }

  wordButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      handleWordClick(button);
    });
  });

  function resetAudioButton(button) {
    if (!button) return;
    button.classList.remove("is-playing");
    button.setAttribute(
      "aria-label",
      "Play " + (button.dataset.audioLabel || "word")
    );
  }

  document
    .querySelectorAll(".pattern-word-audio")
    .forEach(function (button) {
      button.addEventListener("click", function (event) {
        event.preventDefault();
        event.stopPropagation();
        if (!audio || !button.dataset.audioSrc) return;
        const label = button.dataset.audioLabel || "word";
        if (
          !audio.paused &&
          audio.dataset.src === button.dataset.audioSrc &&
          activeAudioButton === button
        ) {
          audio.pause();
          resetAudioButton(button);
          activeAudioButton = null;
          setStatus("Paused " + label + ".");
          return;
        }
        if (activeAudioButton && activeAudioButton !== button) {
          resetAudioButton(activeAudioButton);
        }
        audio.dataset.src = button.dataset.audioSrc;
        audio.src = button.dataset.audioSrc;
        audio.currentTime = 0;
        activeAudioButton = button;
        button.classList.add("is-playing");
        button.setAttribute("aria-label", "Pause " + label);
        setStatus("Playing " + label + ".");
        const attempt = audio.play();
        if (attempt && typeof attempt.catch === "function") {
          attempt.catch(function () {
            resetAudioButton(button);
            if (activeAudioButton === button) activeAudioButton = null;
            setStatus("Could not play " + label + ".");
          });
        }
      });
    });

  if (audio) {
    audio.addEventListener("ended", function () {
      if (activeAudioButton) resetAudioButton(activeAudioButton);
      activeAudioButton = null;
      setStatus("");
    });
    audio.addEventListener("error", function () {
      if (activeAudioButton) resetAudioButton(activeAudioButton);
      activeAudioButton = null;
      setStatus("That clip could not be played.");
    });
  }

  if (undoBtn) {
    undoBtn.addEventListener("click", function () {
      if (!state.selected.length) return;
      state.selected.pop();
      renderExplore();
      setStatus(
        state.selected.length
          ? "Removed the last cell."
          : "Cleared the strip."
      );
    });
  }
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      clearExplore();
      setStatus("Cleared the strip.");
    });
  }
  if (hintBtn) hintBtn.addEventListener("click", handleHint);
  if (skipBtn) {
    skipBtn.addEventListener("click", function () {
      handleAdvance(true);
    });
  }
  if (nextBtn) {
    nextBtn.addEventListener("click", function () {
      handleAdvance(false);
    });
  }

  if (!words.length) {
    modeButtons.forEach(function (button) {
      if (button.dataset.patternMode === "practice") {
        button.disabled = true;
      }
    });
  }

  if (cellButtons.length) {
    cellButtons.forEach(function (button) {
      button.tabIndex = -1;
    });
    setTabStop(cellButtons[0], false);
  }

  root.dataset.mode = "explore";
  renderWordSolvedStates();
  updateWordProgress();
  renderExplore();
  renderPracticeProgress();
})();
