// Phrasebook: switch register/addressee without a reload, filter the list, and
// play one clip at a time. The server renders the default form, so the page is
// still readable without this file.
document.addEventListener("DOMContentLoaded", function () {
  const root = document.querySelector(".phrasebook");
  const dataEl = document.getElementById("phrasebook-data");
  if (!root || !dataEl) {
    return;
  }

  let rows;
  try {
    rows = JSON.parse(dataEl.textContent);
  } catch (_error) {
    return;
  }

  const byKey = new Map(rows.map(function (row) {
    return [row.key, row];
  }));
  const groups = document.getElementById("phrasebook-groups");
  const searchInput = document.getElementById("phrasebook-q");
  const statusEl = document.getElementById("phrasebook-status");
  const emptyEl = document.getElementById("phrasebook-empty");
  const romanToggle = document.getElementById("phrasebook-roman-toggle");
  const compactToggle = document.getElementById("phrasebook-compact-toggle");
  const playAllButton = document.getElementById("phrasebook-play-all");
  const ttsLang = root.getAttribute("data-tts-lang") || "ko-KR";

  const activeRegister = root.querySelector("[data-register].is-active");
  const activeAddressee = root.querySelector("[data-addressee].is-active");
  let register = activeRegister ? activeRegister.dataset.register : "";
  let addressee = activeAddressee ? activeAddressee.dataset.addressee : "any";

  const sharedAudio = new Audio();
  let playAllToken = 0;
  let playingButton = null;

  function registerOk(form) {
    return !form.register || form.register === register;
  }

  function selectForm(forms) {
    const usable = (forms || []).filter(function (form) {
      return form && form.text;
    });
    if (!usable.length) {
      return null;
    }
    const checks = [
      [function (form) {
        return registerOk(form) && form.addressee === addressee;
      }, "exact"],
      [function (form) {
        return form.addressee === addressee;
      }, "addressee"],
      [function (form) {
        return registerOk(form) && form.addressee === "any";
      }, "register"],
      [function (form) {
        return !form.register;
      }, "neutral"],
      [function (form) {
        return form.addressee === "any";
      }, "closest"],
    ];
    for (let index = 0; index < checks.length; index += 1) {
      const predicate = checks[index][0];
      const match = checks[index][1];
      const found = usable.find(predicate);
      if (found) {
        return { form: found, match: match };
      }
    }
    return { form: usable[0], match: "closest" };
  }

  function stopAudio() {
    sharedAudio.onended = null;
    sharedAudio.pause();
    sharedAudio.removeAttribute("src");
    playingButton = null;
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }

  function stopPlayback() {
    playAllToken += 1;
    stopAudio();
    if (playAllButton) {
      playAllButton.textContent = "Play all";
    }
  }

  function speak(text, done) {
    if (!("speechSynthesis" in window)) {
      if (done) done();
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = ttsLang;
    utterance.rate = 0.85;
    utterance.onend = function () {
      if (done) done();
    };
    window.speechSynthesis.speak(utterance);
  }

  function playButton(button, done, keepQueue) {
    if (!button) {
      if (done) done();
      return;
    }
    if (playingButton === button && !sharedAudio.paused) {
      stopPlayback();
      return;
    }
    stopAudio();
    if (!keepQueue) {
      playAllToken += 1;
    }
    playingButton = button;
    const src = button.dataset.audio;
    const text = button.dataset.text;
    if (src) {
      sharedAudio.src = src;
      sharedAudio.playbackRate = 0.9;
      sharedAudio.onended = function () {
        sharedAudio.onended = null;
        playingButton = null;
        if (done) done();
      };
      const started = sharedAudio.play();
      if (started && started.catch) {
        started.catch(function () {
          speak(text, done);
        });
      }
    } else {
      speak(text, done);
    }
  }

  function visibleRows() {
    if (!groups) {
      return [];
    }
    return Array.from(groups.querySelectorAll(".phrasebook-row")).filter(
      function (row) {
        return !row.hidden;
      }
    );
  }

  function playAll() {
    const queue = visibleRows();
    if (!queue.length) {
      return;
    }
    stopPlayback();
    const token = playAllToken;
    playAllButton.textContent = "Stop";
    let index = 0;

    function next() {
      if (token !== playAllToken || index >= queue.length) {
        stopPlayback();
        return;
      }
      const row = queue[index];
      index += 1;
      const button = row.querySelector("[data-play]");
      playButton(
        button,
        function () {
          window.setTimeout(next, 350);
        },
        true
      );
    }

    next();
  }

  function updateUrl() {
    const params = new URLSearchParams(window.location.search);
    if (register) {
      params.set("register", register);
    } else {
      params.delete("register");
    }
    if (addressee && addressee !== "any") {
      params.set("addressee", addressee);
    } else {
      params.delete("addressee");
    }
    const query = searchInput ? searchInput.value.trim() : "";
    if (query) {
      params.set("q", query);
    } else {
      params.delete("q");
    }
    const queryString = params.toString();
    window.history.replaceState(
      null,
      "",
      window.location.pathname + (queryString ? "?" + queryString : "")
    );
  }

  function renderRow(element, row) {
    const selection = selectForm(row.forms);
    if (!selection) {
      element.hidden = true;
      return;
    }
    const form = selection.form;
    const target = element.querySelector("[data-target]");
    const roman = element.querySelector("[data-roman]");
    const play = element.querySelector("[data-play]");
    const match = element.querySelector("[data-match]");

    target.textContent = form.text;
    roman.textContent = form.transliteration || "";
    roman.hidden = !form.transliteration;
    if (play) {
      play.dataset.audio = form.audio || "";
      play.dataset.text = form.text;
      play.setAttribute("aria-label", "Play " + row.label);
    }
    if (match) {
      match.textContent = selection.match === "exact" ? "" : "Closest form";
    }
    element.dataset.search =
      row.search ||
      [row.label, row.notes || "", form.text, form.transliteration || ""]
        .join(" ")
        .toLowerCase();
  }

  function renderAll() {
    stopPlayback();
    if (groups) {
      groups.querySelectorAll(".phrasebook-row").forEach(function (element) {
        const row = byKey.get(element.dataset.row);
        if (row) {
          renderRow(element, row);
        }
      });
    }
    applyFilter();
  }

  function applyFilter() {
    const needle = searchInput ? searchInput.value.trim().toLowerCase() : "";
    let count = 0;
    if (groups) {
      groups.querySelectorAll(".phrasebook-row").forEach(function (element) {
        const matches = !needle || (element.dataset.search || "").includes(needle);
        element.hidden = !matches;
        if (matches) {
          count += 1;
        }
      });
      groups.querySelectorAll(".phrasebook-group").forEach(function (section) {
        const hasVisible = Array.from(
          section.querySelectorAll(".phrasebook-row")
        ).some(function (row) {
          return !row.hidden;
        });
        section.hidden = !hasVisible;
      });
      const jump = root.querySelector(".phrasebook-jump");
      if (jump) {
        let jumpCount = 0;
        jump.querySelectorAll("[data-category-target]").forEach(function (link) {
          const section = document.getElementById(
            link.dataset.categoryTarget
          );
          const show = !!section && !section.hidden;
          link.hidden = !show;
          if (show) {
            jumpCount += 1;
          }
        });
        jump.hidden = jumpCount === 0;
      }
    }
    if (statusEl) {
      const lens = [];
      const activeReg = root.querySelector("[data-register].is-active");
      if (activeReg) {
        lens.push(activeReg.textContent.trim().replace(/\s+/g, " "));
      }
      const activeAddr = root.querySelector("[data-addressee].is-active");
      if (activeAddr && activeAddr.dataset.addressee !== "any") {
        lens.push(activeAddr.textContent.trim().replace(/\s+/g, " "));
      }
      statusEl.textContent =
        count +
        " phrase" +
        (count === 1 ? "" : "s") +
        (lens.length ? " · " + lens.join(" · ") : "");
    }
    if (emptyEl) {
      emptyEl.hidden = count !== 0;
    }
  }

  function applyRomanPreference() {
    if (!romanToggle) {
      return;
    }
    let hidden = false;
    try {
      hidden = window.localStorage.getItem("kiku-phrasebook-roman") === "1";
    } catch (_error) {
      hidden = false;
    }
    romanToggle.checked = hidden;
    root.classList.toggle("hide-roman", hidden);
  }

  function applyCompactPreference() {
    if (!compactToggle) {
      return;
    }
    let compact = false;
    try {
      compact = window.localStorage.getItem("kiku-phrasebook-compact") === "1";
    } catch (_error) {
      compact = false;
    }
    compactToggle.checked = compact;
    root.classList.toggle("compact", compact);
  }

  document.querySelectorAll("[data-register]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      register = link.dataset.register;
      document.querySelectorAll("[data-register]").forEach(function (node) {
        const active = node === link;
        node.classList.toggle("is-active", active);
        node.setAttribute("aria-current", active ? "true" : "false");
      });
      renderAll();
      updateUrl();
    });
  });

  document.querySelectorAll("[data-addressee]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      addressee = link.dataset.addressee;
      document.querySelectorAll("[data-addressee]").forEach(function (node) {
        const active = node === link;
        node.classList.toggle("is-active", active);
        node.setAttribute("aria-current", active ? "true" : "false");
      });
      renderAll();
      updateUrl();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      stopPlayback();
      applyFilter();
      updateUrl();
    });
  }

  const searchForm = root.querySelector(".phrasebook-toolbar");
  if (searchForm) {
    searchForm.addEventListener("submit", function (event) {
      if (searchInput) {
        event.preventDefault();
        applyFilter();
        updateUrl();
      }
    });
  }

  if (groups) {
    groups.addEventListener("click", function (event) {
      const button = event.target.closest("[data-play]");
      if (!button) {
        return;
      }
      playAllToken += 1;
      playButton(button);
    });
  }

  if (playAllButton) {
    playAllButton.addEventListener("click", function () {
      if (playAllButton.textContent === "Stop") {
        stopPlayback();
      } else {
        playAll();
      }
    });
  }

  if (romanToggle) {
    romanToggle.addEventListener("change", function () {
      root.classList.toggle("hide-roman", romanToggle.checked);
      try {
        window.localStorage.setItem(
          "kiku-phrasebook-roman",
          romanToggle.checked ? "1" : "0"
        );
      } catch (_error) {
        /* private mode */
      }
    });
  }

  if (compactToggle) {
    compactToggle.addEventListener("change", function () {
      root.classList.toggle("compact", compactToggle.checked);
      try {
        window.localStorage.setItem(
          "kiku-phrasebook-compact",
          compactToggle.checked ? "1" : "0"
        );
      } catch (_error) {
        /* private mode */
      }
    });
  }

  function isTypingTarget(target) {
    return !!(
      target &&
      target.closest &&
      target.closest("input, textarea, select, [contenteditable='true']")
    );
  }

  document.addEventListener("keydown", function (event) {
    if (
      event.key === "/" &&
      searchInput &&
      !isTypingTarget(event.target)
    ) {
      event.preventDefault();
      searchInput.focus();
      searchInput.select();
      return;
    }
    if (
      event.key === "Escape" &&
      document.activeElement === searchInput
    ) {
      searchInput.value = "";
      applyFilter();
      updateUrl();
      searchInput.blur();
    }
  });

  applyRomanPreference();
  applyCompactPreference();
  applyFilter();
});
