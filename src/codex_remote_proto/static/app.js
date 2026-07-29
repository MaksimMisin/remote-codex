const state = {
  mode: "readonly",
  status: null,
  threads: [],
  selectedThreadId: null,
  selectedThread: null,
  loading: false,
  pendingMessageText: null,
};

const elements = {
  statusLine: document.querySelector("#status-line"),
  threadList: document.querySelector("#thread-list"),
  threadSearch: document.querySelector("#thread-search"),
  newThread: document.querySelector("#new-thread"),
  chatView: document.querySelector("#chat-view"),
  composer: document.querySelector("#composer"),
  messageInput: document.querySelector("#message-input"),
  composerStatus: document.querySelector("#composer-status"),
  cwdInput: document.querySelector("#cwd-input"),
  modeDescription: document.querySelector("#mode-description"),
  modeButtons: Array.from(document.querySelectorAll(".mode-button")),
  messageTemplate: document.querySelector("#message-template"),
};

function modeDescription(mode) {
  return mode === "readonly"
    ? "Full file reads, live web search, no edits, no confirmations."
    : "Full filesystem access, live web search, zero confirmation prompts.";
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch (error) {
      // Ignore JSON parsing errors for plain-text responses.
    }
    throw new Error(detail);
  }
  return response.json();
}

function renderStatus() {
  if (!state.status) {
    elements.statusLine.textContent = "Connecting...";
    return;
  }
  const account = state.status.account;
  const model = [state.status.model, state.status.modelReasoningEffort]
    .filter(Boolean)
    .join(" · ");
  if (account?.email) {
    elements.statusLine.textContent = [
      `${account.email} · ${account.planType || account.type}`,
      model,
    ].filter(Boolean).join(" · ");
  } else if (account?.type) {
    elements.statusLine.textContent = [
      `${account.type} auth active`,
      model,
    ].filter(Boolean).join(" · ");
  } else if (state.status.requiresOpenaiAuth) {
    elements.statusLine.textContent = "Codex auth required";
  } else {
    elements.statusLine.textContent = "No auth required";
  }
}

function renderThreads() {
  elements.threadList.innerHTML = "";
  for (const thread of state.threads) {
    const button = document.createElement("button");
    button.className = "thread-row";
    if (thread.id === state.selectedThreadId) {
      button.classList.add("active");
    }
    button.type = "button";
    button.innerHTML = `
      <span class="thread-preview">${escapeHtml(thread.preview || "(empty thread)")}</span>
      <span class="thread-meta">${escapeHtml(thread.cwd || "")}</span>
    `;
    button.addEventListener("click", () => {
      void loadThread(thread.id);
    });
    elements.threadList.appendChild(button);
  }
  if (!state.threads.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No saved threads yet.";
    elements.threadList.appendChild(empty);
  }
}

function buildPendingThread(text) {
  return {
    thread: {
      id: "pending-new-thread",
      preview: text,
      cwd: elements.cwdInput.value.trim() || state.status?.defaultCwd || "",
      pending: true,
    },
    messages: [
      {
        id: "pending-user",
        role: "user",
        kind: "userMessage",
        text,
      },
      {
        id: "pending-assistant",
        role: "assistant",
        kind: "agentMessage",
        text: "Waiting for Codex to respond...",
        phase: "pending",
      },
    ],
    pending: true,
  };
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderMessages() {
  const thread = state.selectedThread;
  elements.chatView.innerHTML = "";
  elements.chatView.classList.toggle("empty", !thread);
  if (!thread) {
    elements.chatView.innerHTML = `
      <div class="empty-state">
        <p class="eyebrow">Prototype</p>
        <h2>Load a thread or start a new one</h2>
        <p>This UI reads and writes Codex's native thread history through <code>app-server</code>.</p>
      </div>
    `;
    return;
  }

  const header = document.createElement("section");
  header.className = "thread-header";
  if (thread.pending) {
    header.classList.add("is-pending");
  }
  header.innerHTML = `
    <p class="eyebrow">Thread ${escapeHtml(thread.thread.id)}</p>
    <h2>${escapeHtml(thread.thread.preview || "Untitled thread")}</h2>
    <p class="muted">${escapeHtml(thread.thread.cwd || "")}</p>
  `;
  elements.chatView.appendChild(header);

  for (const message of thread.messages) {
    const node = elements.messageTemplate.content.firstElementChild.cloneNode(true);
    node.classList.add(`role-${message.role}`);
    if (message.phase === "pending" || thread.pending) {
      node.classList.add("is-pending");
    }
    node.querySelector(".message-meta").textContent = labelForMessage(message);
    node.querySelector(".message-body").textContent = message.text || "";
    elements.chatView.appendChild(node);
  }

  if (!thread.messages.length) {
    const placeholder = document.createElement("p");
    placeholder.className = "muted";
    placeholder.textContent = "Thread is empty. Send the first message.";
    elements.chatView.appendChild(placeholder);
  }

  elements.chatView.scrollTop = elements.chatView.scrollHeight;
}

function labelForMessage(message) {
  if (message.role === "user") {
    return "User";
  }
  if (message.role === "assistant") {
    if (message.phase === "pending") {
      return "Assistant · pending";
    }
    return message.phase ? `Assistant · ${message.phase}` : "Assistant";
  }
  return message.kind === "commandExecution" ? "Tool · command" : "Tool";
}

async function loadStatus() {
  state.status = await request("/api/status");
  renderStatus();
  elements.cwdInput.value = state.status.defaultCwd || "";
}

async function loadThreads(search = "") {
  const query = new URLSearchParams();
  if (search) {
    query.set("search", search);
  }
  const payload = await request(`/api/threads?${query.toString()}`);
  state.threads = payload.data;
  renderThreads();
}

async function loadThread(threadId) {
  state.selectedThreadId = threadId;
  renderThreads();
  state.selectedThread = await request(`/api/threads/${threadId}`);
  renderMessages();
}

async function createThread() {
  state.selectedThreadId = null;
  state.selectedThread = null;
  renderMessages();
}

function setBusy(busy, text) {
  state.loading = busy;
  elements.composerStatus.textContent = text;
  elements.messageInput.disabled = busy;
  elements.modeButtons.forEach((button) => {
    button.disabled = busy;
  });
}

async function sendMessage(event) {
  event.preventDefault();
  const text = elements.messageInput.value.trim();
  if (!text || state.loading) {
    return;
  }
  try {
    setBusy(true, "Waiting for Codex...");
    if (!state.selectedThreadId) {
      state.pendingMessageText = text;
      state.selectedThread = buildPendingThread(text);
      renderMessages();
      const payload = await request("/api/messages", {
        method: "POST",
        body: JSON.stringify({
          text,
          mode: state.mode,
          cwd: elements.cwdInput.value.trim() || null,
        }),
      });
      elements.messageInput.value = "";
      state.pendingMessageText = null;
      state.selectedThreadId = payload.thread.id;
      state.selectedThread = payload;
      renderMessages();
      await loadThreads(elements.threadSearch.value.trim());
      setBusy(false, "Ready.");
      return;
    }
    const payload = await request(`/api/threads/${state.selectedThreadId}/messages`, {
      method: "POST",
      body: JSON.stringify({
        text,
        mode: state.mode,
        cwd: elements.cwdInput.value.trim() || null,
      }),
    });
    elements.messageInput.value = "";
    state.selectedThread = payload;
    renderMessages();
    await loadThreads(elements.threadSearch.value.trim());
    setBusy(false, "Ready.");
  } catch (error) {
    state.pendingMessageText = null;
    setBusy(false, error.message || "Request failed");
  }
}

function setMode(mode) {
  state.mode = mode;
  elements.modeDescription.textContent = modeDescription(mode);
  for (const button of elements.modeButtons) {
    button.classList.toggle("active", button.dataset.mode === mode);
  }
}

function wireEvents() {
  elements.threadSearch.addEventListener("input", () => {
    void loadThreads(elements.threadSearch.value.trim());
  });
  elements.newThread.addEventListener("click", async () => {
    await createThread();
    renderThreads();
  });
  elements.composer.addEventListener("submit", sendMessage);
  for (const button of elements.modeButtons) {
    button.addEventListener("click", () => {
      setMode(button.dataset.mode);
    });
  }
}

async function bootstrap() {
  wireEvents();
  setMode(state.mode);
  try {
    await loadStatus();
    await loadThreads();
  } catch (error) {
    elements.statusLine.textContent = error.message || "Failed to load";
    elements.composerStatus.textContent = error.message || "Failed to load";
  }
}

void bootstrap();
