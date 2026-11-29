/* Speech to Text front end.
 *
 * Live transcription uses the browser's built-in Web Speech API (no API key, no cost).
 * Saving and the dashboard talk to the FastAPI CRUD endpoints under /api/transcriptions.
 */
(() => {
  "use strict";

  const PAGE_SIZE = 10;
  const SpeechRecognitionImpl = window.SpeechRecognition || window.webkitSpeechRecognition;

  const $ = (id) => document.getElementById(id);
  const els = {
    lang: $("lang"), toggle: $("toggle"), status: $("status"),
    final: $("final"), interim: $("interim"), placeholder: $("placeholder"),
    save: $("save"), speak: $("speak"), clear: $("clear"),
    rows: $("rows"), empty: $("empty"), count: $("count"),
    prev: $("prev"), next: $("next"), searchForm: $("search-form"), search: $("search"),
    dialog: $("edit-dialog"), editForm: $("edit-form"), editText: $("edit-text"),
    editLang: $("edit-lang"), editCancel: $("edit-cancel"),
  };

  // ---------- Live recording state ----------
  let recognition = null;
  let listening = false;
  let finalText = "";
  let startedAt = 0;

  function setStatus(message) { els.status.textContent = message; }

  function refreshTranscriptView(interim = "") {
    els.final.textContent = finalText;
    els.interim.textContent = interim;
    els.placeholder.hidden = Boolean(finalText || interim);
    els.save.disabled = !finalText.trim();
    els.speak.disabled = !finalText.trim();
  }

  function startListening() {
    if (!SpeechRecognitionImpl) {
      setStatus("This browser does not support speech recognition. Try Chrome or Edge.");
      return;
    }
    recognition = new SpeechRecognitionImpl();
    recognition.lang = els.lang.value;
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        if (result.isFinal) {
          finalText += result[0].transcript.trim() + " ";
        } else {
          interim += result[0].transcript;
        }
      }
      refreshTranscriptView(interim);
    };

    recognition.onerror = (event) => {
      // "no-speech" and "aborted" are benign; the rest stop the session.
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        listening = false;
        setStatus("Microphone permission denied.");
      } else if (event.error !== "no-speech" && event.error !== "aborted") {
        setStatus("Recognition error: " + event.error);
      }
    };

    recognition.onend = () => {
      // Chrome ends continuous sessions after silence; restart while the user still wants to talk.
      if (listening) {
        recognition.start();
      } else {
        els.toggle.textContent = "Start recording";
        els.toggle.classList.add("primary");
        setStatus("Stopped");
      }
    };

    try {
      recognition.start();
    } catch (err) {
      setStatus("Could not start microphone: " + err.message);
      return;
    }
    listening = true;
    startedAt = Date.now();
    els.toggle.textContent = "Stop recording";
    els.toggle.classList.remove("primary");
    setStatus("Listening… (" + els.lang.options[els.lang.selectedIndex].text + ")");
  }

  function stopListening() {
    listening = false;
    if (recognition) recognition.stop();
    refreshTranscriptView();
  }

  els.toggle.addEventListener("click", () => (listening ? stopListening() : startListening()));

  els.clear.addEventListener("click", () => {
    finalText = "";
    refreshTranscriptView();
    setStatus(listening ? "Listening…" : "Idle");
  });

  els.speak.addEventListener("click", () => {
    if (!("speechSynthesis" in window)) {
      setStatus("Text-to-speech is not supported in this browser.");
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(finalText.trim());
    utterance.lang = els.lang.value;
    window.speechSynthesis.speak(utterance);
  });

  els.save.addEventListener("click", async () => {
    const text = finalText.trim();
    if (!text) return;
    const durationSeconds = startedAt ? Math.round((Date.now() - startedAt) / 100) / 10 : null;
    els.save.disabled = true;
    try {
      await api("/api/transcriptions", {
        method: "POST",
        body: { text, language: els.lang.value, source: "browser", duration_seconds: durationSeconds },
      });
      setStatus("Saved");
      finalText = "";
      refreshTranscriptView();
      page = 0;
      loadList();
    } catch (err) {
      setStatus("Save failed: " + err.message);
      els.save.disabled = false;
    }
  });

  // ---------- API helper ----------
  async function api(path, { method = "GET", body } = {}) {
    const options = { method, headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    const response = await fetch(path, options);
    if (response.status === 204) return null;
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join("; ") : data.detail;
      throw new Error(detail || response.statusText);
    }
    return data;
  }

  // ---------- Dashboard (CRUD) ----------
  let page = 0;
  let query = "";

  function formatDate(iso) {
    return new Date(iso).toLocaleString();
  }

  function cell(text, className) {
    const td = document.createElement("td");
    if (className) td.className = className;
    td.textContent = text;
    return td;
  }

  function renderRows(items) {
    els.rows.replaceChildren();
    for (const item of items) {
      const tr = document.createElement("tr");
      tr.append(
        cell(String(item.id)),
        cell(item.text, "text"),
        cell(item.language || "—"),
        cell(item.source),
        cell(formatDate(item.created_at)),
      );

      const actions = document.createElement("td");
      actions.className = "actions";

      const edit = document.createElement("button");
      edit.textContent = "Edit";
      edit.addEventListener("click", () => openEdit(item));

      const del = document.createElement("button");
      del.textContent = "Delete";
      del.className = "danger";
      del.addEventListener("click", () => removeItem(item));

      actions.append(edit, del);
      tr.append(actions);
      els.rows.append(tr);
    }
  }

  async function loadList() {
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(page * PAGE_SIZE),
    });
    if (query) params.set("q", query);
    try {
      const data = await api("/api/transcriptions?" + params.toString());
      renderRows(data.items);
      els.empty.hidden = data.total > 0;
      const first = data.total ? data.offset + 1 : 0;
      const last = Math.min(data.offset + data.limit, data.total);
      els.count.textContent = `Showing ${first}–${last} of ${data.total}`;
      els.prev.disabled = page === 0;
      els.next.disabled = last >= data.total;
    } catch (err) {
      setStatus("Could not load transcriptions: " + err.message);
    }
  }

  els.prev.addEventListener("click", () => { if (page > 0) { page -= 1; loadList(); } });
  els.next.addEventListener("click", () => { page += 1; loadList(); });

  els.searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    query = els.search.value.trim();
    page = 0;
    loadList();
  });

  // Edit
  let editingId = null;

  function openEdit(item) {
    editingId = item.id;
    els.editText.value = item.text;
    els.editLang.value = item.language || "";
    els.dialog.showModal();
  }

  els.editCancel.addEventListener("click", () => els.dialog.close());

  els.editForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api(`/api/transcriptions/${editingId}`, {
        method: "PUT",
        body: { text: els.editText.value, language: els.editLang.value.trim() || null },
      });
      els.dialog.close();
      loadList();
    } catch (err) {
      setStatus("Update failed: " + err.message);
    }
  });

  // Delete
  async function removeItem(item) {
    if (!window.confirm(`Delete transcription #${item.id}? This cannot be undone.`)) return;
    try {
      await api(`/api/transcriptions/${item.id}`, { method: "DELETE" });
      if (els.rows.children.length === 1 && page > 0) page -= 1;
      loadList();
    } catch (err) {
      setStatus("Delete failed: " + err.message);
    }
  }

  // ---------- Init ----------
  refreshTranscriptView();
  if (!SpeechRecognitionImpl) {
    els.toggle.disabled = true;
    setStatus("Speech recognition is not supported in this browser. Use Chrome or Edge.");
  }
  loadList();
})();
