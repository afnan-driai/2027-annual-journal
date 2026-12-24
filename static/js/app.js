let authMode = "login";
let currentUser = null;
let goalsState = [];
let trackersState = [];
let notesState = [];
let pages = []; // [{ kind: "goals" | "tracker" | "note", index: number }]
let currentPageIdx = 0;
let editingTrackerId = null;

const heroStage = document.getElementById("stage-hero");
const authStage = document.getElementById("stage-auth");
const journalStage = document.getElementById("stage-journal");
const pixelPicker = document.getElementById("pixel-picker");
const pageContentEl = document.getElementById("book-page-content");

function closePixelPicker() {
  pixelPicker.classList.add("hidden");
  pixelPicker.innerHTML = "";
}

document.addEventListener("click", (e) => {
  if (
    !pixelPicker.classList.contains("hidden") &&
    !pixelPicker.contains(e.target) &&
    !e.target.classList.contains("pixel-cell")
  ) {
    closePixelPicker();
  }
});

document.getElementById("begin-journey-btn").addEventListener("click", () => {
  heroStage.classList.add("leaving");
  setTimeout(() => {
    heroStage.classList.add("hidden");
    authStage.classList.remove("hidden");
  }, 380);
});

document.getElementById("tab-login").addEventListener("click", () => setAuthMode("login"));
document.getElementById("tab-signup").addEventListener("click", () => setAuthMode("signup"));

function setAuthMode(mode) {
  authMode = mode;
  document.getElementById("tab-login").classList.toggle("active", mode === "login");
  document.getElementById("tab-signup").classList.toggle("active", mode === "signup");
  document.getElementById("name-field").classList.toggle("hidden", mode !== "signup");
  document.getElementById("auth-error").textContent = "";
}

document.getElementById("auth-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    display_name: document.getElementById("auth-name").value,
    email: document.getElementById("auth-email").value,
    password: document.getElementById("auth-password").value,
  };
  const endpoint = authMode === "signup" ? "/api/auth/signup" : "/api/auth/login";
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("auth-error").textContent = data.error || "Authentication failed.";
    return;
  }
  await enterJournal();
});

async function enterJournal() {
  const meRes = await fetch("/api/me");
  if (!meRes.ok) return;

  const { user, kofi_url } = await meRes.json();
  currentUser = user;

  const kofiLink = document.getElementById("kofi-link");
  if (kofiLink && kofi_url) {
    kofiLink.href = kofi_url;
  }

  document.documentElement.setAttribute("data-theme", user.theme || "cozy");
  document.getElementById("theme-select").value = user.theme || "cozy";
  document.getElementById("settings-name").value = user.display_name;

  heroStage.classList.add("hidden");
  authStage.classList.add("hidden");
  journalStage.classList.remove("hidden");

  await Promise.all([refreshBookData(), loadNotifications()]);
}

async function refreshBookData() {
  const [gRes, tRes, nRes] = await Promise.all([
    fetch("/api/goals"),
    fetch("/api/trackers"),
    fetch("/api/notes"),
  ]);
  goalsState = gRes.ok ? (await gRes.json()).goals || [] : [];
  trackersState = tRes.ok ? (await tRes.json()).trackers || [] : [];
  notesState = nRes.ok ? (await nRes.json()).notes || [] : [];

  rebuildPages();
  renderCurrentPage();
}

function rebuildPages() {
  pages = [{ kind: "goals", index: 0 }];
  trackersState.forEach((_, idx) => pages.push({ kind: "tracker", index: idx }));
  notesState.forEach((_, idx) => pages.push({ kind: "note", index: idx }));
  if (currentPageIdx >= pages.length) currentPageIdx = Math.max(0, pages.length - 1);
}

function renderCurrentPage() {
  closePixelPicker();
  const page = pages[currentPageIdx] || { kind: "goals", index: 0 };
  document.getElementById("page-indicator").textContent = `Page ${currentPageIdx + 1} of ${pages.length}`;
  document.getElementById("prev-page-btn").disabled = currentPageIdx === 0;

  if (page.kind === "goals") {
    renderGoalsPage();
  } else if (page.kind === "tracker") {
    renderTrackerPage(trackersState[page.index]);
  } else {
    renderNotePage(notesState[page.index]);
  }
}

// Book navigation
document.getElementById("prev-page-btn").addEventListener("click", () => {
  if (currentPageIdx > 0) {
    currentPageIdx -= 1;
    renderCurrentPage();
  }
});

const nextPromptModal = document.getElementById("next-page-prompt-modal");

document.getElementById("next-page-btn").addEventListener("click", () => {
  const current = pages[currentPageIdx];
  const next = pages[currentPageIdx + 1];
  if (next) {
    currentPageIdx += 1;
    renderCurrentPage();
    return;
  }
  if (current && current.kind === "tracker") {
    nextPromptModal.showModal();
  }
});

document.getElementById("jump-goals-btn").addEventListener("click", () => {
  currentPageIdx = 0;
  renderCurrentPage();
});
document.getElementById("jump-trackers-btn").addEventListener("click", () => {
  const idx = pages.findIndex((p) => p.kind === "tracker");
  if (idx !== -1) { currentPageIdx = idx; renderCurrentPage(); }
});
document.getElementById("jump-notes-btn").addEventListener("click", () => {
  const idx = pages.findIndex((p) => p.kind === "note");
  if (idx !== -1) { currentPageIdx = idx; renderCurrentPage(); }
  else createAndOpenNotePage();
});

document.getElementById("prompt-add-tracker-btn").addEventListener("click", () => {
  nextPromptModal.close();
  openTrackerModal(null);
});
document.getElementById("prompt-add-note-btn").addEventListener("click", async () => {
  nextPromptModal.close();
  await createAndOpenNotePage();
});

// Theme changer
document.getElementById("theme-select").addEventListener("change", async (e) => {
  const theme = e.target.value;
  document.documentElement.setAttribute("data-theme", theme);
  await fetch("/api/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ theme }),
  });
});

// Page 1: Welcome + Split-plate flexible goals
function renderGoalsPage() {
  const achieved = goalsState.filter((g) => g.completed).length;
  pageContentEl.innerHTML = `
    <div class="welcome-header">
      <h1>Welcome, ${escapeHtml(currentUser?.display_name || "Friend")}!</h1>
      <span>${achieved} / ${goalsState.length} achieved</span>
    </div>
    <form id="add-goal-form" class="goal-add-bar">
      <input type="text" id="new-goal-input" placeholder="Write a goal for 2027..." required />
      <button type="submit" class="primary-btn">+ Add Goal</button>
    </form>
    <div class="goals-split-plate">
      <div id="goals-col-left" class="goals-col"></div>
      <div class="goals-divider" aria-hidden="true"></div>
      <div id="goals-col-right" class="goals-col"></div>
    </div>
  `;

  const leftCol = document.getElementById("goals-col-left");
  const rightCol = document.getElementById("goals-col-right");
  const splitIdx = Math.ceil(goalsState.length / 2);

  goalsState.forEach((g, idx) => {
    const row = document.createElement("div");
    row.className = `goal-line ${g.completed ? "achieved" : ""}`;
    row.innerHTML = `
      <input type="text" class="goal-input" value="${escapeAttr(g.title)}" aria-label="Goal ${idx + 1}" />
      <button type="button" class="goal-dot-btn" title="${g.completed ? "Mark unachieved" : "Mark achieved"}"></button>
      <button type="button" class="goal-delete-btn" title="Remove goal">✕</button>
    `;

    const input = row.querySelector(".goal-input");
    const dotBtn = row.querySelector(".goal-dot-btn");
    const delBtn = row.querySelector(".goal-delete-btn");

    input.addEventListener("change", async () => {
      await fetch(`/api/goals/${g.slot_index}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: input.value, completed: Boolean(g.completed) }),
      });
      await refreshBookData();
    });

    dotBtn.addEventListener("click", async () => {
      await fetch(`/api/goals/${g.slot_index}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: input.value, completed: !g.completed }),
      });
      await refreshBookData();
    });

    delBtn.addEventListener("click", async () => {
      await fetch(`/api/goals/${g.slot_index}`, { method: "DELETE" });
      await refreshBookData();
    });

    (idx < splitIdx ? leftCol : rightCol).appendChild(row);
  });

  document.getElementById("add-goal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("new-goal-input");
    const title = input.value.trim();
    if (!title) return;
    await fetch("/api/goals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    });
    await refreshBookData();
  });
}

// Tracker page with numbered months (1-12) and days (1-31/30/28)
function renderTrackerPage(tracker) {
  if (!tracker) {
    pageContentEl.innerHTML = `<p>No tracker found.</p>`;
    return;
  }

  const colorMap = Object.fromEntries((tracker.options || []).map((o) => [o.id, o.color_hex]));
  pageContentEl.innerHTML = `
    <div class="tracker-top">
      <h2>${escapeHtml(tracker.name)}</h2>
      <div class="tracker-controls">
        <button type="button" id="edit-tracker-btn" class="ghost-btn">Edit Name & Colors</button>
        <select id="page-chart-type">
          ${["pie", "bar", "area", "radar", "line"].map((t) =>
            `<option value="${t}" ${tracker.chart_type === t ? "selected" : ""}>${t.toUpperCase()}</option>`
          ).join("")}
        </select>
      </div>
    </div>
    <div class="tracker-body">
      <div class="pixel-scroll"></div>
      <div class="legend-col"></div>
      <div class="chart-box"><canvas></canvas></div>
    </div>
  `;

  const legendCol = pageContentEl.querySelector(".legend-col");
  (tracker.options || []).forEach((opt) => {
    const item = document.createElement("div");
    item.className = "legend-item";
    item.innerHTML = `<span class="swatch" style="background:${opt.color_hex}"></span><span>${escapeHtml(opt.label)}</span>`;
    legendCol.appendChild(item);
  });

  const scrollWrap = pageContentEl.querySelector(".pixel-scroll");
  const calendar = document.createElement("div");
  calendar.className = "pixel-calendar";

  const daysHeader = document.createElement("div");
  daysHeader.className = "pixel-days-header";
  for (let d = 1; d <= 31; d++) {
    const dayLabel = document.createElement("span");
    dayLabel.className = "pixel-day-num";
    dayLabel.textContent = String(d);
    daysHeader.appendChild(dayLabel);
  }
  calendar.appendChild(daysHeader);

  for (let m = 0; m < 12; m++) {
    const monthNum = m + 1;
    const daysInMonth = new Date(2027, monthNum, 0).getDate();

    const row = document.createElement("div");
    row.className = "pixel-month-row";

    const monthLabel = document.createElement("span");
    monthLabel.className = "pixel-month-num";
    monthLabel.textContent = String(monthNum);
    row.appendChild(monthLabel);

    const cellsWrap = document.createElement("div");
    cellsWrap.className = "pixel-month-cells";

    for (let d = 1; d <= daysInMonth; d++) {
      const dateStr = `2027-${String(monthNum).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const cell = document.createElement("button");
      cell.type = "button";
      cell.className = "pixel-cell";
      cell.title = `${monthNum}/${d}/2027`;
      cell.textContent = String(d);

      const optId = tracker.entries[dateStr];
      if (optId && colorMap[optId]) cell.style.background = colorMap[optId];
      cell.addEventListener("click", () => openPixelPicker(cell, tracker, dateStr));
      cellsWrap.appendChild(cell);
    }

    row.appendChild(cellsWrap);
    calendar.appendChild(row);
  }

  scrollWrap.appendChild(calendar);

  document.getElementById("edit-tracker-btn").addEventListener("click", () => openTrackerModal(tracker));
  document.getElementById("page-chart-type").addEventListener("change", async (e) => {
    await fetch(`/api/trackers/${tracker.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chart_type: e.target.value }),
    });
    await refreshBookData();
  });

  renderTrackerChart(pageContentEl.querySelector("canvas"), tracker);
}

function openPixelPicker(anchorEl, tracker, dateStr) {
  pixelPicker.innerHTML = `<div class="pixel-picker-date">${dateStr}</div>`;

  (tracker.options || []).forEach((opt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pixel-picker-option";
    const active = tracker.entries[dateStr] === opt.id;
    btn.innerHTML = `<span class="swatch" style="background:${opt.color_hex}"></span><span>${escapeHtml(opt.label)}${active ? " ✓" : ""}</span>`;
    btn.addEventListener("click", async () => {
      await fetch(`/api/trackers/${tracker.id}/entries`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ entry_date: dateStr, option_id: opt.id }),
      });
      closePixelPicker();
      await refreshBookData();
    });
    pixelPicker.appendChild(btn);
  });

  const clearBtn = document.createElement("button");
  clearBtn.type = "button";
  clearBtn.className = "pixel-picker-option";
  clearBtn.textContent = "Clear pixel";
  clearBtn.addEventListener("click", async () => {
    await fetch(`/api/trackers/${tracker.id}/entries`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ entry_date: dateStr, option_id: null }),
    });
    closePixelPicker();
    await refreshBookData();
  });
  pixelPicker.appendChild(clearBtn);

  const rect = anchorEl.getBoundingClientRect();
  pixelPicker.classList.remove("hidden");
  const top = Math.min(window.innerHeight - 220, rect.bottom + 6);
  const left = Math.min(window.innerWidth - 210, Math.max(12, rect.left));
  pixelPicker.style.top = `${Math.max(12, top)}px`;
  pixelPicker.style.left = `${left}px`;
}

// Note page
async function createAndOpenNotePage() {
  const res = await fetch("/api/notes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: `Note #${notesState.length + 1}`, content: "" }),
  });
  if (res.ok) {
    await refreshBookData();
    const notePageIdx = pages.findIndex((p) => p.kind === "note" && p.index === notesState.length - 1);
    if (notePageIdx !== -1) {
      currentPageIdx = notePageIdx;
      renderCurrentPage();
    }
  }
}

document.getElementById("add-note-page-btn").addEventListener("click", createAndOpenNotePage);

function renderNotePage(note) {
  if (!note) return;
  pageContentEl.innerHTML = `
    <div class="tracker-top">
      <span style="color:var(--muted);">Journal Note Page</span>
      <button type="button" id="delete-note-btn" class="ghost-btn">Delete Note</button>
    </div>
    <input type="text" id="note-title" class="note-title-input" value="${escapeAttr(note.title)}" />
    <textarea id="note-content" class="note-textarea" placeholder="Write freely on this page...">${escapeHtml(note.content || "")}</textarea>
  `;

  const titleEl = document.getElementById("note-title");
  const contentEl = document.getElementById("note-content");

  const saveNote = () => fetch(`/api/notes/${note.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: titleEl.value, content: contentEl.value }),
  });

  titleEl.addEventListener("change", saveNote);
  contentEl.addEventListener("change", saveNote);

  document.getElementById("delete-note-btn").addEventListener("click", async () => {
    await fetch(`/api/notes/${note.id}`, { method: "DELETE" });
    await refreshBookData();
  });
}

// Create / Edit Tracker modal
const trackerModal = document.getElementById("tracker-modal");
const optionsBuilder = document.getElementById("options-builder");

function addOptionRow(label = "", color = "#F5B777") {
  const row = document.createElement("div");
  row.className = "option-row";
  row.innerHTML = `
    <input type="text" class="opt-label" placeholder="Option name" value="${escapeAttr(label)}" required />
    <input type="color" class="opt-color" value="${color}" />
  `;
  optionsBuilder.appendChild(row);
}

function openTrackerModal(tracker) {
  editingTrackerId = tracker ? tracker.id : null;
  document.getElementById("tracker-modal-title").textContent = tracker
    ? "Edit Tracker Name & Colors"
    : "Create Custom Pixel Tracker";
  document.getElementById("tracker-name").value = tracker ? tracker.name : "";
  document.getElementById("tracker-chart-type").value = tracker ? tracker.chart_type : "pie";
  optionsBuilder.innerHTML = "";

  if (tracker && tracker.options?.length) {
    tracker.options.forEach((o) => addOptionRow(o.label, o.color_hex));
  } else {
    addOptionRow("Great", "#4B7BEC");
    addOptionRow("Okay", "#A57DF5");
  }
  trackerModal.showModal();
}

document.getElementById("open-create-tracker-btn").addEventListener("click", () => openTrackerModal(null));
document.getElementById("add-option-btn").addEventListener("click", () => addOptionRow());

document.getElementById("tracker-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const options = [...optionsBuilder.querySelectorAll(".option-row")].map((row) => ({
    label: row.querySelector(".opt-label").value,
    color_hex: row.querySelector(".opt-color").value,
  }));
  const payload = {
    name: document.getElementById("tracker-name").value,
    chart_type: document.getElementById("tracker-chart-type").value,
    options,
  };

  if (editingTrackerId) {
    await fetch(`/api/trackers/${editingTrackerId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } else {
    const res = await fetch("/api/trackers", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    await refreshBookData();
    if (res.ok) {
      const trackerPageIdx = pages.findIndex((p) => p.kind === "tracker" && p.index === trackersState.length - 1);
      if (trackerPageIdx !== -1) currentPageIdx = trackerPageIdx;
    }
  }
  trackerModal.close();
  await refreshBookData();
});

// Settings, Feedback & Notifications
const settingsModal = document.getElementById("settings-modal");
document.getElementById("open-settings-btn").addEventListener("click", () => settingsModal.showModal());
document.getElementById("settings-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ display_name: document.getElementById("settings-name").value }),
  });
  settingsModal.close();
  await enterJournal();
});
document.getElementById("logout-btn").addEventListener("click", async () => {
  await fetch("/api/auth/logout", { method: "POST" });
  location.reload();
});

const feedbackModal = document.getElementById("feedback-modal");
document.getElementById("open-feedback-btn").addEventListener("click", () => feedbackModal.showModal());
document.getElementById("feedback-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      category: document.getElementById("feedback-category").value,
      message: document.getElementById("feedback-message").value,
    }),
  });
  document.getElementById("feedback-message").value = "";
  feedbackModal.close();
});

const notifModal = document.getElementById("notif-modal");
async function loadNotifications() {
  const res = await fetch("/api/notifications");
  if (!res.ok) return;
  const { notifications, unread_count } = await res.json();
  const badge = document.getElementById("notif-badge");
  badge.textContent = unread_count;
  badge.classList.toggle("hidden", unread_count === 0);

  const list = document.getElementById("notif-list");
  list.innerHTML = notifications.map((n) => `
    <div style="padding:.6rem 0;border-bottom:1px solid var(--border);">
      <strong>${escapeHtml(n.title)}</strong>
      <p style="margin:.25rem 0 0;color:var(--muted);">${escapeHtml(n.message)}</p>
    </div>
  `).join("");
}

document.getElementById("open-notif-btn").addEventListener("click", async () => {
  notifModal.showModal();
  await fetch("/api/notifications/read", { method: "POST" });
  await loadNotifications();
});

document.querySelectorAll(".close-modal").forEach((btn) => {
  btn.addEventListener("click", (e) => e.target.closest("dialog").close());
});

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function escapeAttr(str) {
  return escapeHtml(str).replace(/"/g, "&quot;");
}

fetch("/api/me").then((r) => { if (r.ok) enterJournal(); });