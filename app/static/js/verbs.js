// Verb-table audio: one shared <audio> element, one clip per form.
// The first press of a form asks the server to generate and cache the clip;
// after that the button carries the URL and plays instantly.
(function () {
  const audio = document.getElementById("verb-audio");
  const status = document.getElementById("verb-audio-status");
  if (!audio) {
    return;
  }

  const csrfToken =
    (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  let active = null;

  function setStatus(message) {
    if (status) {
      status.textContent = message;
    }
  }

  function clearPlaying() {
    if (active) {
      active.classList.remove("is-playing");
    }
    active = null;
  }

  function markPlaying(button) {
    if (active && active !== button) {
      active.classList.remove("is-playing");
    }
    active = button;
    button.classList.add("is-playing");
  }

  function play(button, url) {
    audio.src = url;
    audio.currentTime = 0;
    markPlaying(button);
    setStatus("Playing " + (button.dataset.text || ""));
    const attempt = audio.play();
    if (attempt && typeof attempt.catch === "function") {
      attempt.catch(function (error) {
        clearPlaying();
        if (error && error.name === "NotAllowedError") {
          // Mobile browsers can drop the gesture while a clip is generated.
          // The URL is stored now, so the next tap starts inside the gesture.
          setStatus("Tap play again to hear that form.");
        } else {
          setStatus("Could not play that form.");
        }
      });
    }
  }

  audio.addEventListener("ended", function () {
    clearPlaying();
    setStatus("");
  });

  audio.addEventListener("error", function () {
    clearPlaying();
    setStatus("That clip could not be played.");
  });

  async function resolveUrl(button) {
    if (button.dataset.audioUrl) {
      return button.dataset.audioUrl;
    }

    button.classList.add("is-loading");
    button.setAttribute("aria-busy", "true");
    setStatus("Generating " + (button.dataset.text || "audio") + "…");
    try {
      const response = await fetch("/api/verbs/audio", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({
          language: button.dataset.language,
          slug: button.dataset.slug,
          row: button.dataset.row,
          column: button.dataset.column,
        }),
      });
      const data = await response.json().catch(function () {
        return {};
      });
      if (!response.ok || !data.audio_path) {
        throw new Error(data.error || "Could not generate audio");
      }
      button.dataset.audioUrl = data.audio_path;
      return data.audio_path;
    } finally {
      button.classList.remove("is-loading");
      button.removeAttribute("aria-busy");
    }
  }

  document.addEventListener("click", function (event) {
    const button = event.target.closest(".verb-play");
    if (!button) {
      return;
    }
    event.preventDefault();

    // A stored clip plays inside the tap. Generating one is a network round
    // trip, so that path may need a second tap on mobile.
    if (button.dataset.audioUrl) {
      play(button, button.dataset.audioUrl);
      return;
    }

    if (button.dataset.loading === "1") {
      return;
    }
    button.dataset.loading = "1";
    resolveUrl(button)
      .then(function (url) {
        play(button, url);
      })
      .catch(function (error) {
        clearPlaying();
        setStatus(error.message || "Could not play that form.");
      })
      .finally(function () {
        delete button.dataset.loading;
      });
  });
})();
