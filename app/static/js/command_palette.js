// Global command palette: navigate, run actions, and jump to a phrase without
// a page reload. The index is fetched once per page load; matching is local.
document.addEventListener("DOMContentLoaded", function () {
  const dialog = document.getElementById("command-palette");
  const trigger = document.getElementById("command-trigger");
  if (!dialog || !trigger) {
    return;
  }

  const input = document.getElementById("command-input");
  const resultsEl = document.getElementById("command-results");
  const statusEl = document.getElementById("command-status");
  const closeButton = document.getElementById("command-close");
  const language = dialog.dataset.language || "ko";
  const indexUrl = dialog.dataset.indexUrl;
  const lookupUrl = dialog.dataset.lookupUrl;
  const languageUrl = dialog.dataset.languageUrl;
  const RECENT_KEY = "kiku-command-recent";
  const FREQ_KEY = "kiku-command-frequency";

  let index = null;
  let indexPromise = null;
  let query = "";
  let options = [];
  let active = 0;
  let lastFocus = null;

  function normalize(value) {
    return String(value || "").toLocaleLowerCase();
  }

  function readStorage(key, fallback) {
    try {
      const parsed = JSON.parse(window.localStorage.getItem(key));
      return parsed === null ? fallback : parsed;
    } catch (_error) {
      return fallback;
    }
  }

  function writeStorage(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (_error) {
      /* private mode */
    }
  }

  function loadIndex() {
    if (index) {
      return Promise.resolve(index);
    }
    if (!indexPromise) {
      const url = new URL(indexUrl, window.location.origin);
      url.searchParams.set("lang", language);
      indexPromise = fetch(url, {
        headers: { Accept: "application/json" },
      })
        .then(function (response) {
          if (!response.ok) {
            throw new Error("Command index unavailable");
          }
          return response.json();
        })
        .then(function (data) {
          index = {
            commands: data.commands || [],
            phrases: data.phrases || [],
          };
          return index;
        })
        .catch(function (error) {
          indexPromise = null;
          throw error;
        });
    }
    return indexPromise;
  }

  function scoreText(value, needle) {
    const text = normalize(value);
    if (!text || !needle) {
      return 0;
    }
    if (text === needle) {
      return 1000;
    }
    if (text.startsWith(needle)) {
      return 820;
    }
    const words = text.split(/[^\p{L}\p{N}]+/u).filter(Boolean);
    if (words.some(function (word) {
      return word.startsWith(needle);
    })) {
      return 660;
    }
    if (text.includes(needle)) {
      return 460;
    }
    if (needle.length < 2) {
      return 0;
    }
    // Subsequence match is the last resort: "gm" still finds "Good morning".
    let cursor = 0;
    for (const character of needle) {
      cursor = text.indexOf(character, cursor);
      if (cursor === -1) {
        return 0;
      }
      cursor += 1;
    }
    return 220;
  }

  function scoreItem(item, needle) {
    const fields = [
      [item.label, 1],
      [item.keywords, 0.8],
      [item.search, 0.8],
      [item.description, 0.55],
      [item.category, 0.65],
    ];
    let best = 0;
    fields.forEach(function (entry) {
      const score = scoreText(entry[0], needle) * entry[1];
      if (score > best) {
        best = score;
      }
    });
    return best;
  }

  function allItems() {
    if (!index) {
      return [];
    }
    return index.commands.concat(index.phrases);
  }

  function recentItems() {
    if (!index) {
      return [];
    }
    const byId = new Map(
      allItems().map(function (item) {
        return [item.id, item];
      })
    );
    return readStorage(RECENT_KEY, [])
      .map(function (id) {
        return byId.get(id);
      })
      .filter(Boolean);
  }

  function lookupItem(term) {
    const trimmed = term.trim();
    if (!trimmed) {
      return null;
    }
    const url = new URL(lookupUrl, window.location.origin);
    url.searchParams.set("q", trimmed);
    url.searchParams.set("run", "1");
    return {
      id: "lookup:" + normalize(trimmed),
      type: "lookup",
      group: "Look up",
      label: "Look up “" + trimmed + "”",
      description: "Translate and save a new phrase",
      url: url.pathname + url.search,
      keywords: "translate new phrase",
    };
  }

  function matches() {
    const needle = normalize(query.trim());
    const recentIds = readStorage(RECENT_KEY, []);
    const frequencies = readStorage(FREQ_KEY, {});

    if (!index) {
      return [];
    }

    if (!needle) {
      const recent = recentItems().map(function (item) {
        return Object.assign({}, item, { group: "Recent", score: 2000 });
      });
      const navigate = index.commands
        .filter(function (item) {
          return item.type === "navigate";
        })
        .map(function (item) {
          return Object.assign({}, item, { group: "Navigate", score: 100 });
        });
      const actions = index.commands
        .filter(function (item) {
          return item.type === "action";
        })
        .map(function (item) {
          return Object.assign({}, item, { group: "Actions", score: 90 });
        });
      return recent
        .concat(navigate.slice(0, 6))
        .concat(actions.slice(0, 5));
    }

    const scored = [];
    allItems().forEach(function (item) {
      let score = scoreItem(item, needle);
      if (!score) {
        return;
      }
      if (recentIds.includes(item.id)) {
        score += 120;
      }
      score += Math.min(60, (frequencies[item.id] || 0) * 8);
      scored.push(Object.assign({}, item, { score: score }));
    });

    const fallback = lookupItem(query);
    if (fallback) {
      fallback.score = 300;
      scored.push(fallback);
    }

    scored.sort(function (left, right) {
      if (right.score !== left.score) {
        return right.score - left.score;
      }
      return left.label.localeCompare(right.label);
    });

    const groups = [];
    const counts = {};
    scored.forEach(function (item) {
      const group =
        item.type === "phrase"
          ? "Phrases"
          : item.type === "lookup"
            ? "Look up"
            : "Pages & actions";
      counts[group] = (counts[group] || 0) + 1;
      if (counts[group] <= 7) {
        groups.push(Object.assign({}, item, { group: group }));
      }
    });
    return groups.slice(0, 18);
  }

  function highlight(element, text, needle) {
    const source = String(text || "");
    if (!needle) {
      element.textContent = source;
      return;
    }
    const lower = normalize(source);
    let cursor = 0;
    let found = lower.indexOf(needle, cursor);
    if (found === -1) {
      element.textContent = source;
      return;
    }
    while (found !== -1) {
      if (found > cursor) {
        element.appendChild(document.createTextNode(source.slice(cursor, found)));
      }
      const mark = document.createElement("mark");
      mark.textContent = source.slice(found, found + needle.length);
      element.appendChild(mark);
      cursor = found + needle.length;
      found = lower.indexOf(needle, cursor);
    }
    if (cursor < source.length) {
      element.appendChild(document.createTextNode(source.slice(cursor)));
    }
  }

  function typeLabel(type) {
    if (type === "navigate") {
      return "Page";
    }
    if (type === "action") {
      return "Action";
    }
    if (type === "lookup") {
      return "Look up";
    }
    return "Phrase";
  }

  function setActive(next) {
    if (!options.length) {
      active = 0;
      input.removeAttribute("aria-activedescendant");
      return;
    }
    active = (next + options.length) % options.length;
    const nodes = resultsEl.querySelectorAll("[role='option']");
    nodes.forEach(function (node, index) {
      node.setAttribute("aria-selected", index === active ? "true" : "false");
    });
    const current = nodes[active];
    if (current) {
      input.setAttribute("aria-activedescendant", current.id);
      current.scrollIntoView({ block: "nearest" });
    }
  }

  function renderItems(items) {
    active = 0;
    resultsEl.textContent = "";
    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "command-empty";
      empty.textContent = query
        ? "No matches. Press Enter to look up this phrase."
        : "Start typing to search pages, phrases, and actions.";
      resultsEl.appendChild(empty);
      statusEl.textContent = query
        ? "No results"
        : "Type to search";
      input.removeAttribute("aria-activedescendant");
      return;
    }

    const groups = new Map();
    items.forEach(function (item) {
      if (!groups.has(item.group)) {
        groups.set(item.group, []);
      }
      groups.get(item.group).push(item);
    });

    const ordered = [];
    let indexCounter = 0;
    groups.forEach(function (groupItems, groupName) {
      const groupEl = document.createElement("div");
      groupEl.className = "command-group";
      groupEl.setAttribute("role", "group");
      groupEl.setAttribute("aria-label", groupName);

      const heading = document.createElement("p");
      heading.className = "command-group-label";
      heading.textContent = groupName;
      groupEl.appendChild(heading);

      groupItems.forEach(function (item) {
        const option = document.createElement("button");
        option.type = "button";
        option.className = "command-option";
        option.id = "command-option-" + indexCounter;
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", "false");
        option.tabIndex = -1;
        option.dataset.commandIndex = String(indexCounter);
        ordered.push(item);

        const main = document.createElement("span");
        main.className = "command-option-main";
        const label = document.createElement("span");
        label.className = "command-option-label";
        highlight(label, item.label, normalize(query.trim()));
        main.appendChild(label);

        const meta = document.createElement("span");
        meta.className = "command-option-meta";
        meta.textContent = item.description || "";
        main.appendChild(meta);
        option.appendChild(main);

        const type = document.createElement("span");
        type.className = "command-type";
        type.textContent = typeLabel(item.type);
        option.appendChild(type);

        option.addEventListener("click", function () {
          choose(item);
        });
        option.addEventListener("mouseenter", function () {
          setActive(Number(option.dataset.commandIndex));
        });
        groupEl.appendChild(option);
        indexCounter += 1;
      });

      resultsEl.appendChild(groupEl);
    });

    if (query.trim()) {
      const fallback = items.find(function (item) {
        return item.type === "lookup";
      });
      statusEl.textContent =
        items.length +
        " result" +
        (items.length === 1 ? "" : "s") +
        (fallback ? " · Enter opens the first match" : "");
    } else {
      statusEl.textContent =
        items.length +
        " suggestion" +
        (items.length === 1 ? "" : "s");
    }
    options = ordered;
    setActive(0);
  }

  function render() {
    if (!index) {
      statusEl.textContent = "Loading…";
      return;
    }
    renderItems(matches());
  }

  function choose(item) {
    if (!item) {
      return;
    }
    const recent = readStorage(RECENT_KEY, []).filter(function (id) {
      return id !== item.id;
    });
    recent.unshift(item.id);
    writeStorage(RECENT_KEY, recent.slice(0, 8));
    const frequencies = readStorage(FREQ_KEY, {});
    frequencies[item.id] = (frequencies[item.id] || 0) + 1;
    const topFrequencies = Object.entries(frequencies)
      .sort(function (left, right) {
        return right[1] - left[1];
      })
      .slice(0, 80);
    writeStorage(FREQ_KEY, Object.fromEntries(topFrequencies));

    if (item.action === "switch-language" && item.code) {
      const csrf = document.querySelector('meta[name="csrf-token"]');
      const form = document.createElement("form");
      form.method = "post";
      form.action = languageUrl;
      const csrfInput = document.createElement("input");
      csrfInput.type = "hidden";
      csrfInput.name = "csrf_token";
      csrfInput.value = csrf ? csrf.content : "";
      const codeInput = document.createElement("input");
      codeInput.type = "hidden";
      codeInput.name = "code";
      codeInput.value = item.code;
      form.appendChild(csrfInput);
      form.appendChild(codeInput);
      document.body.appendChild(form);
      close();
      form.submit();
      return;
    }

    if (item.url) {
      close();
      window.location.assign(item.url);
    }
  }

  function open() {
    if (dialog.open) {
      input.focus();
      return;
    }
    lastFocus = document.activeElement;
    if (typeof dialog.showModal === "function") {
      dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
    trigger.setAttribute("aria-expanded", "true");
    input.value = "";
    query = "";
    active = 0;
    options = [];
    resultsEl.textContent = "";
    statusEl.textContent = "Loading…";
    input.focus();
    loadIndex()
      .then(function () {
        render();
      })
      .catch(function () {
        statusEl.textContent = "Search is unavailable. Try again.";
      });
  }

  function close() {
    if (typeof dialog.close === "function" && dialog.open) {
      dialog.close();
    } else {
      dialog.removeAttribute("open");
    }
    trigger.setAttribute("aria-expanded", "false");
  }

  trigger.addEventListener("click", open);
  closeButton.addEventListener("click", close);

  dialog.addEventListener("close", function () {
    trigger.setAttribute("aria-expanded", "false");
    if (lastFocus && typeof lastFocus.focus === "function") {
      lastFocus.focus();
    }
  });

  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) {
      close();
    }
  });

  document.addEventListener("keydown", function (event) {
    if ((event.metaKey || event.ctrlKey) && normalize(event.key) === "k") {
      event.preventDefault();
      if (dialog.open) {
        close();
      } else {
        open();
      }
    }
  });

  input.addEventListener("input", function () {
    query = input.value;
    render();
  });

  input.addEventListener("keydown", function (event) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive(active + 1);
      return;
    }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive(active - 1);
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      if (options[active]) {
        choose(options[active]);
      } else {
        const fallback = lookupItem(query);
        if (fallback) {
          choose(fallback);
        }
      }
    }
  });

  dialog.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      close();
    }
  });
});
