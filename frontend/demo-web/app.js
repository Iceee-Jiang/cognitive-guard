const messagesEl = document.getElementById("messages");
const formEl = document.getElementById("chat-form");
const messageEl = document.getElementById("message");
const modeEl = document.getElementById("mode");
const overrideEl = document.getElementById("override");
const resetBtn = document.getElementById("reset-btn");
const summaryBtn = document.getElementById("summary-btn");
const imageInputEl = document.getElementById("image-input");
const imagePreviewEl = document.getElementById("image-preview");
const fileInputEl = document.getElementById("file-input");
const filePreviewEl = document.getElementById("file-preview");
const historyListEl = document.getElementById("history-list");
const newChatBtn = document.getElementById("new-chat-btn");

const STORE_KEY = "cognitive-guard-conversations";
const MAX_CONVERSATIONS = 20;
const history = [];
const displayMessages = [];
let sessionId = `web-${Date.now()}`;
let currentConversationId = `conv-${Date.now()}`;
let lastDecisionView = { mode: "guard" };
let knowledgeTrace = [];
let requestSerial = 0;
const pendingImages = [];
const pendingFiles = [];
const MAX_FILES = 4;
const MAX_FILE_BYTES = 8000000;
const ALLOWED_FILE_EXT = new Set([
  ".txt", ".md", ".py", ".json", ".csv", ".html", ".css", ".js", ".ts",
  ".java", ".c", ".cpp", ".h", ".tex", ".xml", ".yaml", ".yml", ".sql",
  ".r", ".go", ".rs", ".log", ".pdf",
]);
const MATH_DELIMITERS = [
  { left: "$$", right: "$$", display: true },
  { left: "\\[", right: "\\]", display: true },
  { left: "$", right: "$", display: false },
  { left: "\\(", right: "\\)", display: false },
];

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function protectMath(text) {
  const blocks = [];
  const protectedText = text.replace(
    /\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?:\\\$|[^$\n])+\$/g,
    (match) => {
      const token = `@@MATH${blocks.length}@@`;
      blocks.push(match);
      return token;
    }
  );
  return { protectedText, blocks };
}

function restoreMath(html, blocks) {
  return blocks.reduce(
    (current, block, index) => current.replaceAll(`@@MATH${index}@@`, escapeHtml(block)),
    html
  );
}

function renderRichText(text) {
  const source = text || "";
  const { protectedText, blocks } = protectMath(source);
  const rawHtml = window.marked
    ? window.marked.parse(protectedText, { breaks: true })
    : `<p>${escapeHtml(protectedText)}</p>`;
  const restored = restoreMath(rawHtml, blocks);
  if (window.DOMPurify) {
    return window.DOMPurify.sanitize(restored, {
      ADD_TAGS: ["img"],
      ADD_ATTR: ["src", "alt", "title"],
    });
  }
  return restored;
}

function renderMath(element) {
  if (!window.renderMathInElement) return;
  window.renderMathInElement(element, {
    delimiters: MATH_DELIMITERS,
    throwOnError: false,
  });
}

function addBubble(role, text, images = [], files = [], options = {}) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.innerHTML = renderRichText(text);
  images.forEach((src) => {
    const image = document.createElement("img");
    image.src = src;
    image.alt = "上传的图片";
    bubble.appendChild(image);
  });
  if (files.length) {
    const list = document.createElement("div");
    list.className = "download-list";
    files.forEach((file) => {
      const chip = document.createElement("div");
      chip.className = role === "assistant" ? "download-chip" : "file-chip";
      if (role === "assistant" && file.data) {
        const link = document.createElement("a");
        link.href = file.data;
        link.download = file.name || "reply.txt";
        link.textContent = `下载 ${file.name || "文件"}`;
        chip.appendChild(link);
      } else {
        chip.textContent = file.name || "附件";
      }
      list.appendChild(chip);
    });
    bubble.appendChild(list);
  }
  messagesEl.appendChild(bubble);
  renderMath(bubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  if (options.record !== false) {
    displayMessages.push({
      role,
      text,
      images: [...images],
      files: files.map((file) => ({ ...file })),
    });
  }
}

function conversationTitle(messages) {
  const firstUser = messages.find((item) => item.role === "user" && item.text);
  const raw = (firstUser?.text || "未命名对话").replace(/\s+/g, " ").trim();
  return raw.length > 22 ? `${raw.slice(0, 22)}…` : raw;
}

function formatTime(timestamp) {
  const date = new Date(timestamp);
  const pad = (value) => String(value).padStart(2, "0");
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function loadStore() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
    return {
      activeId: parsed.activeId || null,
      conversations: Array.isArray(parsed.conversations) ? parsed.conversations : [],
    };
  } catch (error) {
    return { activeId: null, conversations: [] };
  }
}

function stripHeavyPayload(conversation) {
  return {
    ...conversation,
    messages: (conversation.messages || []).map((item) => ({
      ...item,
      images: [],
      files: (item.files || []).map((file) => ({ name: file.name, mime: file.mime })),
    })),
    history: (conversation.history || []).map((item) => ({
      role: item.role,
      content: typeof item.content === "string" ? item.content : "[多模态内容未完整保存]",
    })),
  };
}

function saveStore(store) {
  const payload = {
    activeId: store.activeId,
    conversations: store.conversations.slice(0, MAX_CONVERSATIONS),
  };
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(payload));
    return;
  } catch (error) {
    payload.conversations = payload.conversations.map(stripHeavyPayload);
  }
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(payload));
  } catch (error) {
    payload.conversations = payload.conversations.slice(0, 8).map(stripHeavyPayload);
    localStorage.setItem(STORE_KEY, JSON.stringify(payload));
  }
}

function conversationCreatedAt(conversation) {
  if (conversation && conversation.createdAt) return conversation.createdAt;
  const match = /^conv-(\d+)$/.exec((conversation && conversation.id) || "");
  if (match) return Number(match[1]);
  return (conversation && conversation.updatedAt) || 0;
}

function sortedConversations(conversations) {
  return [...conversations].sort((left, right) => conversationCreatedAt(right) - conversationCreatedAt(left));
}

function snapshotConversation(existing) {
  return {
    id: currentConversationId,
    sessionId,
    title: conversationTitle(displayMessages),
    createdAt: (existing && existing.createdAt) || conversationCreatedAt({ id: currentConversationId }) || Date.now(),
    updatedAt: Date.now(),
    messages: displayMessages.map((item) => ({
      role: item.role,
      text: item.text,
      images: [...(item.images || [])],
      files: (item.files || []).map((file) => ({ ...file })),
    })),
    history: history.map((item) => ({ ...item })),
    lastDecisionView,
    knowledgeTrace: knowledgeTrace.map((item) => ({ ...item })),
  };
}

function persistCurrentConversation() {
  if (!displayMessages.length && !history.length) {
    const store = loadStore();
    store.activeId = currentConversationId;
    store.conversations = store.conversations.filter((item) => item.id !== currentConversationId);
    saveStore(store);
    renderHistoryList();
    return;
  }
  const store = loadStore();
  const existing = store.conversations.find((item) => item.id === currentConversationId);
  const snapshot = snapshotConversation(existing);
  store.conversations = sortedConversations([
    snapshot,
    ...store.conversations.filter((item) => item.id !== currentConversationId),
  ]).slice(0, MAX_CONVERSATIONS);
  store.activeId = currentConversationId;
  saveStore(store);
  renderHistoryList();
}

function resetComposer() {
  pendingImages.length = 0;
  pendingFiles.length = 0;
  messageEl.value = "";
  renderImagePreview();
  renderFilePreview();
}

function clearVisibleChat() {
  history.length = 0;
  displayMessages.length = 0;
  messagesEl.innerHTML = "";
  resetComposer();
  lastDecisionView = { mode: modeEl.value };
  knowledgeTrace = [];
  renderDecision(lastDecisionView);
  renderKnowledgeGraph();
}

function startNewConversation() {
  requestSerial += 1;
  persistCurrentConversation();
  currentConversationId = `conv-${Date.now()}`;
  sessionId = `web-${Date.now()}`;
  clearVisibleChat();
  const store = loadStore();
  store.activeId = currentConversationId;
  saveStore(store);
  renderHistoryList();
}

function restoreConversation(conversation) {
  requestSerial += 1;
  persistCurrentConversation();
  currentConversationId = conversation.id;
  sessionId = conversation.sessionId || `web-${Date.now()}`;
  history.length = 0;
  displayMessages.length = 0;
  messagesEl.innerHTML = "";
  resetComposer();
  (conversation.history || []).forEach((item) => history.push(item));
  (conversation.messages || []).forEach((item) => {
    addBubble(item.role, item.text, item.images || [], item.files || [], { record: true });
  });
  lastDecisionView = conversation.lastDecisionView || { mode: modeEl.value };
  knowledgeTrace = Array.isArray(conversation.knowledgeTrace) ? conversation.knowledgeTrace.map((item) => ({ ...item })) : [];
  renderDecision(lastDecisionView);
  renderKnowledgeGraph();
  const store = loadStore();
  store.activeId = currentConversationId;
  saveStore(store);
  renderHistoryList();
}

function deleteConversation(conversationId) {
  requestSerial += 1;
  const store = loadStore();
  store.conversations = store.conversations.filter((item) => item.id !== conversationId);
  if (conversationId === currentConversationId) {
    currentConversationId = `conv-${Date.now()}`;
    sessionId = `web-${Date.now()}`;
    clearVisibleChat();
    store.activeId = currentConversationId;
  }
  saveStore(store);
  renderHistoryList();
}

function renderHistoryList() {
  const store = loadStore();
  historyListEl.innerHTML = "";
  if (!store.conversations.length) {
    const empty = document.createElement("p");
    empty.className = "history-empty";
    empty.textContent = "还没有历史对话。先聊几句，再点清空或新对话。";
    historyListEl.appendChild(empty);
    return;
  }
  sortedConversations(store.conversations).forEach((conversation) => {
    const item = document.createElement("div");
    item.className = `history-item${conversation.id === currentConversationId ? " active" : ""}`;
    const open = document.createElement("button");
    open.type = "button";
    open.className = "ghost";
    open.style.border = "0";
    open.style.padding = "0";
    open.style.background = "transparent";
    open.style.textAlign = "left";
    const title = document.createElement("strong");
    title.textContent = conversation.title || "未命名对话";
    const meta = document.createElement("span");
    meta.textContent = formatTime(conversationCreatedAt(conversation) || Date.now());
    open.appendChild(title);
    open.appendChild(meta);
    open.addEventListener("click", () => restoreConversation(conversation));
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost history-delete";
    remove.textContent = "删除";
    remove.addEventListener("click", (event) => {
      event.stopPropagation();
      deleteConversation(conversation.id);
    });
    item.appendChild(open);
    item.appendChild(remove);
    historyListEl.appendChild(item);
  });
}

function bootConversations() {
  const store = loadStore();
  const active = store.conversations.find((item) => item.id === store.activeId);
  if (active) {
    currentConversationId = active.id;
    sessionId = active.sessionId || sessionId;
    (active.history || []).forEach((item) => history.push(item));
    (active.messages || []).forEach((item) => {
      addBubble(item.role, item.text, item.images || [], item.files || [], { record: true });
    });
    lastDecisionView = active.lastDecisionView || { mode: modeEl.value };
    knowledgeTrace = Array.isArray(active.knowledgeTrace) ? active.knowledgeTrace.map((item) => ({ ...item })) : [];
    renderDecision(lastDecisionView);
    renderKnowledgeGraph();
  }
  renderHistoryList();
}

function setHealth(ok, title, meta) {
  document.getElementById("health-dot").className = `dot ${ok ? "ok" : "bad"}`;
  document.getElementById("health-text").textContent = title;
  document.getElementById("health-meta").textContent = meta;
}

function renderDecision(data) {
  const policy = data.policy;
  const gate = data.gate_decision;
  const badge = document.getElementById("badge");
  if (!policy || !gate) {
    badge.className = "badge idle";
    badge.textContent = data.mode === "raw" ? "普通模型直出" : "尚未评估";
    document.getElementById("fact-level").textContent = "—";
    document.getElementById("fact-intent").textContent = "—";
    document.getElementById("fact-context").textContent = "—";
    document.getElementById("fact-identity").textContent = "—";
    document.getElementById("fact-knowledge").textContent = "—";
    document.getElementById("rationale").textContent = "发送一条消息后，这里会显示 Gate Agent 的结构化结果。";
    document.getElementById("gate-json").textContent = "{}";
    return;
  }
  badge.className = `badge ${policy.badge_tone}`;
  badge.textContent = `${policy.intervention_level} · ${policy.badge_label}`;
  document.getElementById("fact-level").textContent = policy.intervention_level;
  document.getElementById("fact-intent").textContent = gate.task_intent;
  document.getElementById("fact-context").textContent = gate.learning_context;
  const studentProb = Number(gate.student_probability);
  document.getElementById("fact-identity").textContent = Number.isFinite(studentProb)
    ? `${gate.explicit_student_status} · ${Math.round(studentProb * 100)}%`
    : gate.explicit_student_status;
  document.getElementById("fact-knowledge").textContent = gate.knowledge_state;
  document.getElementById("rationale").textContent = policy.policy_reason || gate.rationale;
  document.getElementById("gate-json").textContent = JSON.stringify(gate, null, 2);
}

function renderKnowledgeGraph() {
  const root = document.getElementById("knowledge-graph");
  root.innerHTML = "";
  if (!knowledgeTrace.length) {
    const empty = document.createElement("p");
    empty.className = "graph-empty";
    empty.textContent = "开始学习对话后，这里会按时间显示掌握和待加强的知识点。";
    root.appendChild(empty);
    return;
  }
  knowledgeTrace.forEach((node, index) => {
    const item = document.createElement("div");
    item.className = `graph-node ${node.status === "mastered" ? "mastered" : "needs_support"}`;
    const dot = document.createElement("span");
    dot.className = "graph-dot";
    const body = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = node.label || "知识点";
    const meta = document.createElement("span");
    meta.textContent = node.status === "mastered" ? "已掌握" : "待加强";
    body.appendChild(title);
    body.appendChild(meta);
    item.appendChild(dot);
    item.appendChild(body);
    root.appendChild(item);
    if (index < knowledgeTrace.length - 1) {
      const arrow = document.createElement("div");
      arrow.className = "graph-arrow";
      arrow.textContent = "↓";
      root.appendChild(arrow);
    }
  });
}

function renderImagePreview() {
  imagePreviewEl.innerHTML = "";
  imagePreviewEl.hidden = pendingImages.length === 0;
  pendingImages.forEach((src, index) => {
    const chip = document.createElement("div");
    chip.className = "preview-chip";
    const image = document.createElement("img");
    image.src = src;
    image.alt = `待发送图片 ${index + 1}`;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost";
    remove.textContent = "移除";
    remove.addEventListener("click", () => {
      pendingImages.splice(index, 1);
      renderImagePreview();
    });
    chip.appendChild(image);
    chip.appendChild(remove);
    imagePreviewEl.appendChild(chip);
  });
}

function renderFilePreview() {
  filePreviewEl.innerHTML = "";
  filePreviewEl.hidden = pendingFiles.length === 0;
  pendingFiles.forEach((file, index) => {
    const chip = document.createElement("div");
    chip.className = "file-chip";
    const name = document.createElement("span");
    name.textContent = file.name;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost";
    remove.textContent = "移除";
    remove.addEventListener("click", () => {
      pendingFiles.splice(index, 1);
      renderFilePreview();
    });
    chip.appendChild(name);
    chip.appendChild(remove);
    filePreviewEl.appendChild(chip);
  });
}

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function fileExtension(name) {
  const index = String(name || "").lastIndexOf(".");
  return index >= 0 ? String(name).slice(index).toLowerCase() : "";
}

async function addFiles(fileList) {
  const files = [...fileList].filter((file) => file.type.startsWith("image/"));
  for (const file of files) {
    if (pendingImages.length >= 8) break;
    pendingImages.push(await readFileAsDataUrl(file));
  }
  renderImagePreview();
}

async function addUploads(fileList) {
  for (const file of fileList) {
    if (pendingFiles.length >= MAX_FILES) break;
    const ext = fileExtension(file.name);
    if (!ALLOWED_FILE_EXT.has(ext)) {
      addBubble("assistant", `暂不支持 ${file.name}。请上传文本文件或 PDF。`);
      continue;
    }
    if (file.size > MAX_FILE_BYTES) {
      addBubble("assistant", `${file.name} 超过 8MB，请换一个更小的文件。`);
      continue;
    }
    pendingFiles.push({
      name: file.name,
      mime: file.type || "text/plain",
      data: await readFileAsDataUrl(file),
    });
  }
  renderFilePreview();
}

function buildUserContent(message, images) {
  if (!images.length) return message;
  return [
    { type: "text", text: message || "请看这张图片。" },
    ...images.map((url) => ({ type: "image_url", image_url: { url } })),
  ];
}

async function refreshHealth() {
  try {
    const response = await fetch("/api/v1/health");
    const data = await response.json();
    const mode = data.mock_mode ? "模拟模式（未配置 API Key）" : "已接入模型 API";
    setHealth(true, "后端已连接", `${mode} · Gate ${data.gate_model} · 主模型 ${data.main_model}`);
  } catch (error) {
    setHealth(false, "后端未连接", "请先启动 python -m backend.main");
  }
}

imageInputEl.addEventListener("change", async (event) => {
  await addFiles(event.target.files || []);
  imageInputEl.value = "";
});

fileInputEl.addEventListener("change", async (event) => {
  await addUploads(event.target.files || []);
  fileInputEl.value = "";
});

messageEl.addEventListener("paste", async (event) => {
  const files = [...(event.clipboardData?.files || [])];
  if (!files.length) return;
  event.preventDefault();
  const images = files.filter((file) => file.type.startsWith("image/"));
  const uploads = files.filter((file) => !file.type.startsWith("image/"));
  if (images.length) await addFiles(images);
  if (uploads.length) await addUploads(uploads);
});

formEl.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = messageEl.value.trim();
  const images = [...pendingImages];
  const files = pendingFiles.map((file) => ({ ...file }));
  if (!message && !images.length && !files.length) return;
  const fallbackText = files.length ? "请看这个文件。" : "请看这张图片。";
  addBubble("user", message || fallbackText, images, files);
  messageEl.value = "";
  pendingImages.length = 0;
  pendingFiles.length = 0;
  renderImagePreview();
  renderFilePreview();
  persistCurrentConversation();

  const payload = {
    session_id: sessionId,
    message,
    images,
    files,
    history: history.map((item) => ({ ...item })),
    override: overrideEl.checked,
    override_reason: overrideEl.checked ? "user_clicked_override" : null,
    mode: modeEl.value,
  };
  const activeConversationId = currentConversationId;
  const serial = ++requestSerial;

  try {
    const response = await fetch("/api/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (serial !== requestSerial || activeConversationId !== currentConversationId) return;
    addBubble(
      "assistant",
      data.reply || data.error || data.detail || "没有返回内容",
      [],
      data.files || []
    );
    lastDecisionView = data;
    if (Array.isArray(data.knowledge_trace) && data.knowledge_trace.length) {
      knowledgeTrace = data.knowledge_trace.map((item) => ({ ...item }));
    }
    renderDecision(data);
    renderKnowledgeGraph();
    const historyText = data.resolved_message || message || fallbackText;
    const historyImages = data.input_images && data.input_images.length ? data.input_images : images;
    history.push({ role: "user", content: buildUserContent(historyText, historyImages) });
    history.push({ role: "assistant", content: data.reply || "" });
    persistCurrentConversation();
  } catch (error) {
    if (serial !== requestSerial || activeConversationId !== currentConversationId) return;
    addBubble("assistant", "请求失败，请确认后端已经启动。");
    persistCurrentConversation();
  }
});

summaryBtn.addEventListener("click", () => {
  if (!history.length) {
    addBubble("assistant", "当前还没有可总结的学习对话。先聊几轮，再生成总结 PDF。");
    return;
  }
  messageEl.value = "请把当前学习对话总结成 PDF";
  formEl.requestSubmit();
});

resetBtn.addEventListener("click", () => {
  startNewConversation();
});

newChatBtn.addEventListener("click", () => {
  startNewConversation();
});

bootConversations();
refreshHealth();
