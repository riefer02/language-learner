(function () {
  const catalog = document.querySelector("[data-audio-curriculum]");
  if (!catalog) return;

  const language = catalog.dataset.audioCurriculum;
  const entries = Array.from(catalog.querySelectorAll("[data-progress-slug]"));
  const progress = catalog.querySelector("progress");
  const summary = catalog.querySelector("[data-completion-count]");
  const sessionProgress = new Map();
  let storageFailed = false;

  function progressKey(slug) {
    return `kiku-audio-progress:${language}:${slug}`;
  }

  function loadProgress(slug) {
    if (storageFailed) return sessionProgress.get(slug) || {};
    try {
      const entry = JSON.parse(localStorage.getItem(progressKey(slug)));
      return entry && typeof entry === "object" && !Array.isArray(entry) ? entry : {};
    } catch {
      return sessionProgress.get(slug) || {};
    }
  }

  function saveProgress(slug, entry) {
    sessionProgress.set(slug, entry);
    try {
      localStorage.setItem(progressKey(slug), JSON.stringify(entry));
    } catch {
      // The current page can still show progress when browser storage is unavailable.
      storageFailed = true;
    }
  }

  function updateCurriculum() {
    let completed = 0;
    for (const entry of entries) {
      const record = loadProgress(entry.dataset.progressSlug);
      const label = entry.querySelector("[data-lesson-state]");
      if (record.complete === true) completed += 1;
      label.textContent = record.complete === true
        ? "Complete"
        : record.seconds > 0 ? "In progress" : "Not started";
      label.classList.toggle("audio-lesson-complete", record.complete === true);
      label.hidden = false;
    }
    summary.textContent = `${completed} of ${entries.length} complete`;
    progress.value = completed;
    progress.hidden = false;
  }

  updateCurriculum();
  window.addEventListener("storage", updateCurriculum);

  const player = document.getElementById("lesson-player");
  if (!player) return;

  const { slug, version } = player.dataset;
  const status = document.getElementById("lesson-player-status");
  const resume = document.getElementById("audio-resume");
  const complete = document.getElementById("audio-complete");
  const chapters = Array.from(document.querySelectorAll(".audio-chapter[data-start]"), (link) => ({
    link,
    start: Number(link.dataset.start),
  }));
  let activeChapter = -1;
  let hasPlayed = false;
  let lastSavedAt = -Infinity;

  function updateChapter() {
    let current = -1;
    for (let index = 0; index < chapters.length; index += 1) {
      if (chapters[index].start > player.currentTime) break;
      current = index;
    }
    if (current === activeChapter) return;

    chapters[activeChapter]?.link.removeAttribute("aria-current");
    chapters[current]?.link.setAttribute("aria-current", "true");
    activeChapter = current;
  }

  function showStatus(message) {
    status.textContent = message;
    status.hidden = !message;
  }

  function playFrom(seconds) {
    player.currentTime = seconds;
    updateChapter();
    player.play()?.catch(() => {
      if (player.paused && !player.error) showStatus("Press Play to start this chapter.");
    });
  }

  function resumePoint() {
    const record = loadProgress(slug);
    if (record.complete === true || !Number.isFinite(record.seconds) || record.seconds <= 0) return null;
    const start = record.version === version ? record.seconds : chapters[record.chapter]?.start;
    if (!Number.isFinite(start) || start >= player.duration - 1) return null;
    return start;
  }

  function updateButtons() {
    const start = resumePoint();
    resume.hidden = start === null || hasPlayed;
    if (!resume.hidden) {
      const minutes = Math.floor(start / 60);
      const seconds = String(Math.floor(start % 60)).padStart(2, "0");
      resume.textContent = `Resume at ${minutes}:${seconds}`;
    }
    complete.textContent = loadProgress(slug).complete === true ? "Mark incomplete" : "Mark complete";
    complete.hidden = false;
  }

  function savePosition() {
    if (!hasPlayed || player.seeking || !Number.isFinite(player.currentTime) || player.currentTime <= 0) return;
    const record = loadProgress(slug);
    saveProgress(slug, {
      ...record,
      seconds: player.currentTime,
      chapter: activeChapter,
      version,
    });
    lastSavedAt = performance.now();
    updateCurriculum();
  }

  for (const { link, start } of chapters) {
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || player.error) return;
      event.preventDefault();
      playFrom(start);
    });
  }
  resume.addEventListener("click", () => {
    const start = resumePoint();
    if (start !== null) playFrom(start);
  });
  complete.addEventListener("click", () => {
    const record = loadProgress(slug);
    saveProgress(slug, { ...record, complete: record.complete !== true });
    updateCurriculum();
    updateButtons();
  });
  player.addEventListener("timeupdate", () => {
    updateChapter();
    if (!player.paused && performance.now() - lastSavedAt >= 5000) savePosition();
  });
  player.addEventListener("seeking", updateChapter);
  player.addEventListener("loadedmetadata", updateButtons);
  player.addEventListener("playing", () => {
    hasPlayed = true;
    resume.hidden = true;
    showStatus("");
  });
  player.addEventListener("pause", savePosition);
  player.addEventListener("error", () => showStatus("Audio could not load. Try downloading the lesson."));
  window.addEventListener("pagehide", savePosition);
  window.addEventListener("storage", updateButtons);
  updateChapter();
  updateButtons();
})();
